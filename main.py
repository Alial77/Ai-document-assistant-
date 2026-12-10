from document_assistant import document_loader
from document_assistant import text_processor
from document_assistant import chunker
from document_assistant import search
from document_assistant import retriever
from document_assistant import conversation
from document_assistant import llm

HELP = "Commands: help, history, reset, exit"


def display_document_info(document):
    print("\n=== Document Information ===")
    print(f"Name: {document['name']}")
    print(f"Path: {document['path']}")
    print(f"Characters: {len(document['text'])}")


def display_word_frequency(text):
    print("\n=== Word Frequency ===")
    for word, count in search.search_text(text)[:10]:
        print(f"{word}: {count}")


def process_document(filename):
    document = document_loader.load_document(filename)
    document["text"] = text_processor.clean_text(document["text"])

    chunks = chunker.chunk_text(document["text"])
    index = retriever.ChunkIndex(chunks)

    display_document_info(document)
    print(f"Chunks created: {len(chunks)}")
    display_word_frequency(document["text"])

    return document, index


def show_history(messages):
    if not messages:
        print("No conversation history yet.\n")
        return

    for message in messages:
        print(f"\n{message['role'].capitalize()}:")
        print(message["content"])
    print()


def chat(index):
    try:
        llm.get_client()  # fail early if the API key is missing
    except ValueError as e:
        print(f"\nError: {e}")
        return

    print("\n=== Document Assistant ===")
    print("Ask questions about your document.")
    print(HELP + "\n")

    messages = conversation.initialize_conversation()

    while True:
        try:
            question = input("You: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nGoodbye.")
            break

        if not question:
            continue

        command = question.lower()

        if command == "exit":
            print("Ending conversation.")
            break

        if command == "help":
            print(HELP + "\n")
            continue

        if command == "history":
            show_history(messages)
            continue

        if command == "reset":
            conversation.clear_conversation(messages)
            print("Conversation cleared.\n")
            continue

        try:
            answer = llm.ask_document(index, question, messages)
            print(f"\nAssistant: {answer}\n")
        except (ValueError, RuntimeError) as e:
            print(f"Error: {e}\n")


def main():
    print("==============================")
    print("    AI DOCUMENT ASSISTANT")
    print("==============================")

    try:
        filename = input("\nEnter document path: ").strip().strip("\"'")
    except (KeyboardInterrupt, EOFError):
        print("\nGoodbye.")
        return

    try:
        document, index = process_document(filename)
    except (FileNotFoundError, ValueError, OSError) as e:
        print(f"\nError: {e}")
        return

    if not index.chunks:
        print("\nNo text could be extracted from this document "
              "(it may be empty or a scanned PDF).")
        return

    print("\nDocument successfully processed!")
    chat(index)


if __name__ == "__main__":
    main()