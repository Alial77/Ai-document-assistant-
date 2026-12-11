from document_assistant import conversation


def make_history(*roles):
    return [{"role": r, "content": f"{r}-{i}"} for i, r in enumerate(roles)]


def test_initialize_returns_new_empty_list_each_time():
    a = conversation.initialize_conversation()
    b = conversation.initialize_conversation()
    assert a == [] and b == []
    assert a is not b


def test_add_user_message():
    messages = []
    conversation.add_user_message(messages, "hi")
    assert messages == [{"role": "user", "content": "hi"}]


def test_add_assistant_message():
    messages = []
    conversation.add_assistant_message(messages, "hello")
    assert messages == [{"role": "assistant", "content": "hello"}]


def test_messages_keep_order():
    messages = []
    conversation.add_user_message(messages, "q1")
    conversation.add_assistant_message(messages, "a1")
    conversation.add_user_message(messages, "q2")
    assert [m["content"] for m in messages] == ["q1", "a1", "q2"]


def test_recent_messages_empty():
    assert conversation.recent_messages([]) == []


def test_recent_messages_returns_all_when_under_limit():
    history = make_history("user", "assistant", "user", "assistant")
    assert conversation.recent_messages(history, limit=10) == history


def test_recent_messages_respects_limit():
    history = make_history("user", "assistant", "user", "assistant", "user", "assistant")
    result = conversation.recent_messages(history, limit=4)
    assert len(result) <= 4
    assert result == history[-4:]


def test_recent_messages_never_starts_with_assistant():
    history = make_history("user", "assistant", "user", "assistant", "user", "assistant")
    # last 3 = [assistant, user, assistant] -> leading assistant dropped
    result = conversation.recent_messages(history, limit=3)
    assert result[0]["role"] == "user"
    assert result == history[-2:]


def test_recent_messages_only_assistant_messages_returns_empty():
    history = make_history("assistant", "assistant")
    assert conversation.recent_messages(history) == []


def test_recent_messages_does_not_mutate_history():
    history = make_history("user", "assistant", "user", "assistant")
    snapshot = list(history)
    conversation.recent_messages(history, limit=3)
    assert history == snapshot


def test_clear_conversation_empties_in_place():
    messages = make_history("user", "assistant")
    same_list = messages
    conversation.clear_conversation(messages)
    assert messages == []
    assert same_list is messages