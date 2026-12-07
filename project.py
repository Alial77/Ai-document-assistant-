from document_assistant import document_loader
from document_assistant import text_processor
from document_assistant import chunker
from document_assistant import search
from document_assistant import llm


def display_document_info(document):
    print("\n=== Document Information ===")
    print(f"Name: {document['name']}")
    print(f"Path: {document['path']}")
    print(f"Characters: {len(document['text'])}")


def display_word_frequency(text):
    print("\n=== Word Frequency ===")

    results = search.search_text(text)

    for word, count in results[:10]:
        print(f"{word}: {count}")


def process_document(filename):

    # Load document
    document = document_loader.load_document(filename)

    # Clean document text
    document["text"] = text_processor.clean_text(
        document["text"]
    )

    # Split document into chunks
    chunks = chunker.chunk_text(document["text"])

    # Display document information
    display_document_info(document)

    print(f"Chunks created: {len(chunks)}")

    # Display word frequency
    display_word_frequency(document["text"])

    return document, chunks


def chat(document_text):

    print("\n=== Document Assistant ===")
    print("Ask questions about your document.")
    print("Commands: exit, history\n")

    messages = None

    while True:

        question = input("You: ").strip()

        if question.lower() == "exit":
            print("Ending conversation.")
            break

        if question.lower() == "history":

            if messages is None:
                print("No conversation history yet.\n")

            else:
                for message in messages:
                    if message["role"] != "system":
                        print(f"\n{message['role'].capitalize()}:")
                        print(message["content"])

                print()

            continue

        if not question:
            print("Please enter a question.\n")
            continue

        try:
            response, messages = llm.ask_document(
                document_text,
                question,
                messages
            )

            print(f"\nAssistant: {response}\n")

        except (ValueError, RuntimeError) as e:
            print(f"Error: {e}\n")


def main():

    print("==============================")
    print("    AI DOCUMENT ASSISTANT")
    print("==============================")

    filename = input("\nEnter document path: ").strip()
    filename = filename.strip('"')

    try:
        document, chunks = process_document(filename)

    except (FileNotFoundError, ValueError, OSError) as e:
        print(f"\nError: {e}")
        return

    print("\nDocument successfully processed!")

    chat(document["text"])


if __name__ == "__main__":
    main()
