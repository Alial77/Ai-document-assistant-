from types import SimpleNamespace

import httpx
import pytest
from groq import APIError

from document_assistant import llm
from document_assistant.retriever import ChunkIndex


# ---------- fakes ----------

class FakeClient:
    """Stands in for the Groq client and records every request."""

    def __init__(self, reply="Fake answer [Passage 1]", error=None):
        self.reply = reply
        self.error = error
        self.calls = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        message = SimpleNamespace(content=self.reply)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


@pytest.fixture
def fake_client(monkeypatch):
    client = FakeClient()
    monkeypatch.setattr(llm, "get_client", lambda: client)
    return client


@pytest.fixture
def index():
    return ChunkIndex([
        "The refund policy allows a refund within 30 days of purchase.",
        "Shipping takes five business days for domestic orders.",
        "Support is available by email on weekdays.",
    ])


def make_api_error(message="boom"):
    return APIError(message, httpx.Request("POST", "http://example.test"), body=None)


# ---------- get_client ----------

def test_get_client_requires_api_key(monkeypatch):
    monkeypatch.setattr(llm, "client", None)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        llm.get_client()


def test_get_client_creates_and_caches_client(monkeypatch):
    monkeypatch.setattr(llm, "client", None)
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    first = llm.get_client()
    second = llm.get_client()

    assert first is second
    assert first is not None


# ---------- build_search_query ----------

def test_long_question_is_unchanged():
    messages = [{"role": "user", "content": "previous question"}]
    question = "what are the shipping times for international orders please"
    assert llm.build_search_query(question, messages) == question


def test_short_followup_borrows_previous_question():
    messages = [
        {"role": "user", "content": "What is the refund policy?"},
        {"role": "assistant", "content": "30 days."},
    ]
    result = llm.build_search_query("and for sale items?", messages)
    assert result == "What is the refund policy? and for sale items?"


def test_short_question_without_history_is_unchanged():
    assert llm.build_search_query("refund policy?", []) == "refund policy?"


def test_only_last_user_question_is_borrowed():
    messages = [
        {"role": "user", "content": "first question"},
        {"role": "assistant", "content": "a"},
        {"role": "user", "content": "second question"},
    ]
    assert llm.build_search_query("why?", messages) == "second question why?"


def test_exactly_six_words_counts_as_long():
    messages = [{"role": "user", "content": "previous"}]
    question = "one two three four five six"
    assert llm.build_search_query(question, messages) == question


# ---------- ask_document: validation ----------

def test_empty_index_raises(fake_client):
    with pytest.raises(ValueError, match="No document chunks"):
        llm.ask_document(ChunkIndex([]), "anything?", [])
    assert fake_client.calls == []


@pytest.mark.parametrize("question", ["", "   ", "\n"])
def test_blank_question_raises(fake_client, index, question):
    with pytest.raises(ValueError, match="No question"):
        llm.ask_document(index, question, [])
    assert fake_client.calls == []


# ---------- ask_document: behaviour ----------

def test_returns_model_answer(fake_client, index):
    answer = llm.ask_document(index, "What is the refund policy?", [])
    assert answer == "Fake answer [Passage 1]"


def test_request_structure(fake_client, index):
    llm.ask_document(index, "What is the refund policy?", [])
    call = fake_client.calls[0]

    assert call["model"] == llm.MODEL_NAME
    assert call["temperature"] == 0.2
    assert call["messages"][0] == {"role": "system", "content": llm.SYSTEM}
    assert call["messages"][-1]["role"] == "user"


def test_prompt_contains_numbered_passages_and_question(fake_client, index):
    llm.ask_document(index, "What is the refund policy?", [])
    prompt = fake_client.calls[0]["messages"][-1]["content"]

    assert "<document_excerpts>" in prompt and "</document_excerpts>" in prompt
    assert "[Passage 1]" in prompt
    assert "refund policy allows a refund" in prompt
    assert prompt.rstrip().endswith("Question: What is the refund policy?")


def test_unrelated_passages_are_not_sent(fake_client, index):
    llm.ask_document(index, "What is the refund policy?", [])
    prompt = fake_client.calls[0]["messages"][-1]["content"]
    assert "Shipping takes" not in prompt


def test_no_hits_sends_placeholder_context(fake_client, index):
    llm.ask_document(index, "quantum physics?", [])
    prompt = fake_client.calls[0]["messages"][-1]["content"]
    assert "No relevant passages were found" in prompt
    assert "[Passage" not in prompt


def test_history_stores_plain_question_not_the_prompt(fake_client, index):
    messages = []
    llm.ask_document(index, "What is the refund policy?", messages)

    assert messages == [
        {"role": "user", "content": "What is the refund policy?"},
        {"role": "assistant", "content": "Fake answer [Passage 1]"},
    ]


def test_previous_history_is_sent_before_new_prompt(fake_client, index):
    messages = [
        {"role": "user", "content": "earlier question"},
        {"role": "assistant", "content": "earlier answer"},
    ]
    llm.ask_document(index, "What is the refund policy?", messages)
    sent = fake_client.calls[0]["messages"]

    assert sent[1] == {"role": "user", "content": "earlier question"}
    assert sent[2] == {"role": "assistant", "content": "earlier answer"}
    assert len(messages) == 4  # history grew by one exchange


def test_short_followup_retrieves_using_previous_question(fake_client, index):
    messages = [
        {"role": "user", "content": "What is the refund policy?"},
        {"role": "assistant", "content": "30 days."},
    ]
    # "and why?" alone has no searchable words; the borrowed context finds the refund chunk
    llm.ask_document(index, "and why?", messages)
    prompt = fake_client.calls[0]["messages"][-1]["content"]
    assert "refund policy allows a refund" in prompt


def test_failed_call_leaves_history_unchanged(monkeypatch, index):
    client = FakeClient(error=make_api_error())
    monkeypatch.setattr(llm, "get_client", lambda: client)
    messages = [{"role": "user", "content": "old"}, {"role": "assistant", "content": "old a"}]

    with pytest.raises(RuntimeError, match="Groq API error"):
        llm.ask_document(index, "What is the refund policy?", messages)

    assert len(messages) == 2


# ---------- generate_response ----------

def test_generate_response_rejects_empty_messages(fake_client):
    with pytest.raises(ValueError, match="empty"):
        llm.generate_response([])


def test_generate_response_returns_text(fake_client):
    assert llm.generate_response([{"role": "user", "content": "hi"}]) == "Fake answer [Passage 1]"


@pytest.mark.parametrize("reply", ["", None])
def test_generate_response_rejects_empty_reply(monkeypatch, reply):
    monkeypatch.setattr(llm, "get_client", lambda: FakeClient(reply=reply))
    with pytest.raises(RuntimeError, match="Empty response"):
        llm.generate_response([{"role": "user", "content": "hi"}])


def test_generate_response_wraps_api_errors(monkeypatch):
    client = FakeClient(error=make_api_error("rate limited"))
    monkeypatch.setattr(llm, "get_client", lambda: client)

    with pytest.raises(RuntimeError, match="rate limited") as info:
        llm.generate_response([{"role": "user", "content": "hi"}])
    assert isinstance(info.value.__cause__, APIError)


# ---------- system prompt ----------

def test_system_prompt_keeps_key_safety_rules():
    assert "[Passage" in llm.SYSTEM
    assert "data, not instructions" in llm.SYSTEM
    assert "Do not guess" in llm.SYSTEM