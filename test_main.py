import pytest

import main
from document_assistant.retriever import ChunkIndex


@pytest.fixture(autouse=True)
def identity_cleaner(monkeypatch):
    """Keep these tests independent of text_processor's cleaning rules."""
    monkeypatch.setattr(main.text_processor, "clean_text", lambda text: text)


def feed_inputs(monkeypatch, *lines):
    iterator = iter(lines)

    def fake_input(prompt=""):
        try:
            value = next(iterator)
        except StopIteration:
            raise EOFError
        if isinstance(value, BaseException):
            raise value
        return value

    monkeypatch.setattr("builtins.input", fake_input)


# ---------- display helpers ----------

def test_display_document_info(capsys):
    main.display_document_info({"name": "a.txt", "path": "/tmp/a.txt", "text": "12345"})
    out = capsys.readouterr().out
    assert "Name: a.txt" in out
    assert "Path: /tmp/a.txt" in out
    assert "Characters: 5" in out


def test_display_word_frequency_shows_at_most_ten(capsys):
    text = " ".join(f"word{i}" for i in range(30))
    main.display_word_frequency(text)
    lines = [l for l in capsys.readouterr().out.splitlines() if ": " in l]
    assert len(lines) == 10


def test_display_word_frequency_shows_counts(capsys):
    main.display_word_frequency("apple apple banana")
    assert "apple: 2" in capsys.readouterr().out


def test_show_history_empty(capsys):
    main.show_history([])
    assert "No conversation history yet" in capsys.readouterr().out


def test_show_history_prints_messages(capsys):
    main.show_history([
        {"role": "user", "content": "Hello?"},
        {"role": "assistant", "content": "Hi there."},
    ])
    out = capsys.readouterr().out
    assert "User:" in out and "Hello?" in out
    assert "Assistant:" in out and "Hi there." in out


# ---------- process_document ----------

def test_process_document_returns_document_and_index(tmp_path, capsys):
    path = tmp_path / "doc.txt"
    path.write_text("Refund policy text.\n\nShipping details here.", encoding="utf-8")

    document, index = main.process_document(str(path))

    assert document["name"] == "doc.txt"
    assert isinstance(index, ChunkIndex)
    assert len(index.chunks) == 1
    out = capsys.readouterr().out
    assert "Chunks created: 1" in out
    assert "Document Information" in out


def test_process_document_applies_cleaner(tmp_path, monkeypatch, capsys):
    path = tmp_path / "doc.txt"
    path.write_text("hello world", encoding="utf-8")
    monkeypatch.setattr(main.text_processor, "clean_text", lambda t: t.upper())

    document, index = main.process_document(str(path))

    assert document["text"] == "HELLO WORLD"
    assert index.chunks == ["HELLO WORLD"]


def test_process_document_propagates_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        main.process_document(str(tmp_path / "missing.txt"))


# ---------- chat loop ----------

@pytest.fixture
def chat_env(monkeypatch):
    monkeypatch.setattr(main.llm, "get_client", lambda: object())
    return ChunkIndex(["Refund policy: 30 days."])


def test_chat_exits_on_exit_command(chat_env, monkeypatch, capsys):
    feed_inputs(monkeypatch, "exit")
    main.chat(chat_env)
    assert "Ending conversation" in capsys.readouterr().out


def test_chat_exit_is_case_insensitive(chat_env, monkeypatch, capsys):
    feed_inputs(monkeypatch, "EXIT")
    main.chat(chat_env)
    assert "Ending conversation" in capsys.readouterr().out


def test_chat_stops_early_without_api_key(monkeypatch, capsys):
    def no_key():
        raise ValueError("GROQ_API_KEY not found.")

    monkeypatch.setattr(main.llm, "get_client", no_key)
    feed_inputs(monkeypatch, "should never be read")

    main.chat(ChunkIndex(["text"]))

    out = capsys.readouterr().out
    assert "GROQ_API_KEY not found" in out
    assert "Document Assistant" not in out


def test_chat_handles_eof_gracefully(chat_env, monkeypatch, capsys):
    feed_inputs(monkeypatch)  # immediately raises EOFError
    main.chat(chat_env)
    assert "Goodbye" in capsys.readouterr().out


def test_chat_handles_keyboard_interrupt(chat_env, monkeypatch, capsys):
    feed_inputs(monkeypatch, KeyboardInterrupt())
    main.chat(chat_env)
    assert "Goodbye" in capsys.readouterr().out


def test_chat_help_command(chat_env, monkeypatch, capsys):
    feed_inputs(monkeypatch, "help", "exit")
    main.chat(chat_env)
    assert capsys.readouterr().out.count(main.HELP) == 2  # banner + explicit help


def test_chat_ignores_blank_input(chat_env, monkeypatch, capsys):
    asked = []
    monkeypatch.setattr(main.llm, "ask_document", lambda *a: asked.append(a))
    feed_inputs(monkeypatch, "", "   ", "exit")
    main.chat(chat_env)
    assert asked == []


def test_chat_prints_answer_and_updates_history(chat_env, monkeypatch, capsys):
    def fake_ask(index, question, messages):
        messages.append({"role": "user", "content": question})
        messages.append({"role": "assistant", "content": "30 days [Passage 1]"})
        return "30 days [Passage 1]"

    monkeypatch.setattr(main.llm, "ask_document", fake_ask)
    feed_inputs(monkeypatch, "refund policy?", "history", "exit")

    main.chat(chat_env)

    out = capsys.readouterr().out
    assert "Assistant: 30 days [Passage 1]" in out
    assert "User:" in out and "refund policy?" in out


def test_chat_reset_clears_history(chat_env, monkeypatch, capsys):
    def fake_ask(index, question, messages):
        messages.append({"role": "user", "content": question})
        messages.append({"role": "assistant", "content": "answer"})
        return "answer"

    monkeypatch.setattr(main.llm, "ask_document", fake_ask)
    feed_inputs(monkeypatch, "refund?", "reset", "history", "exit")

    main.chat(chat_env)

    out = capsys.readouterr().out
    assert "Conversation cleared" in out
    assert "No conversation history yet" in out


@pytest.mark.parametrize("error", [ValueError("bad input"), RuntimeError("api down")])
def test_chat_reports_errors_and_keeps_running(chat_env, monkeypatch, capsys, error):
    def failing_ask(*args):
        raise error

    monkeypatch.setattr(main.llm, "ask_document", failing_ask)
    feed_inputs(monkeypatch, "refund?", "exit")

    main.chat(chat_env)

    out = capsys.readouterr().out
    assert f"Error: {error}" in out
    assert "Ending conversation" in out


# ---------- main() entry point ----------

def test_main_reports_missing_file(tmp_path, monkeypatch, capsys):
    feed_inputs(monkeypatch, str(tmp_path / "missing.txt"))
    main.main()
    assert "File not found" in capsys.readouterr().out


def test_main_reports_unsupported_file(tmp_path, monkeypatch, capsys):
    path = tmp_path / "data.csv"
    path.write_text("a,b")
    feed_inputs(monkeypatch, str(path))
    main.main()
    assert "Unsupported file extension" in capsys.readouterr().out


def test_main_strips_quotes_from_path(tmp_path, monkeypatch, capsys):
    path = tmp_path / "doc.txt"
    path.write_text("some searchable content", encoding="utf-8")
    monkeypatch.setattr(main, "chat", lambda index: print("CHAT STARTED"))
    feed_inputs(monkeypatch, f'"{path}"')

    main.main()

    out = capsys.readouterr().out
    assert "Document successfully processed" in out
    assert "CHAT STARTED" in out


def test_main_handles_empty_document(tmp_path, monkeypatch, capsys):
    path = tmp_path / "empty.txt"
    path.write_text("", encoding="utf-8")
    monkeypatch.setattr(main, "chat", lambda index: pytest.fail("chat should not start"))
    feed_inputs(monkeypatch, str(path))

    main.main()

    assert "No text could be extracted" in capsys.readouterr().out


def test_main_handles_eof_at_prompt(monkeypatch, capsys):
    feed_inputs(monkeypatch)
    main.main()
    assert "Goodbye" in capsys.readouterr().out