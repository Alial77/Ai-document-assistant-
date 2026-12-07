
def initialize_conversation(system_prompt):
    messages = [
        {"role": "system", "content": system_prompt}
    ]
    return messages


def add_user_message(messages, question):
    if not question.strip():
        raise ValueError("Question cannot be empty.")

    messages.append({
        "role": "user",
        "content": question
    })

    return messages


def add_assistant_message(messages, response):
    messages.append({
        "role": "assistant",
        "content": response
    })

    return messages
