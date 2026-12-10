def initialize_conversation():
    return []


def add_user_message(messages, question):
    messages.append({"role": "user", "content": question})


def add_assistant_message(messages, response):
    messages.append({"role": "assistant", "content": response})


def recent_messages(messages, limit=10):
    """Last `limit` messages, never starting on an assistant reply."""
    recent = messages[-limit:]
    while recent and recent[0]["role"] != "user":
        recent = recent[1:]
    return recent


def clear_conversation(messages):
    messages.clear()