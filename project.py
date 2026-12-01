import sys
from document_assistant.document_loader import load_document
from document_assistant.text_processor import clean_text
from document_assistant.llm import ask_document


def count_characters(text):
    return len(text.replace(" ", ""))


def count_words(text):
    return len(text.split())


def format_summary(name, characters, words):
    return f"File: {name}\nCharacters: {characters}\nWords: {words}"


def main():
    if len(sys.argv) != 2:
        print("Usage: python project.py <filename>")
        sys.exit(1)

    filename = sys.argv[1]

    try:
        document = load_document(filename)
    except (FileNotFoundError, ValueError) as e:
        print(f"Error: {e}")
        sys.exit(1)
    except UnicodeDecodeError:
        print("Error: The file could not be decoded as UTF-8.")
        sys.exit(1)
    except Exception as e:  # corrupt/encrypted PDFs, bad docx, etc.
        print(f"Error: could not read the file ({e})")
        sys.exit(1)

    text = clean_text(document["text"])

    if not text:
        print("Error: no text could be extracted from this file.")
        sys.exit(1)

    print(format_summary(document["name"], count_characters(text), count_words(text)))
    print("-" * 40)

    while True:
        question = input("Ask a question (or 'quit'): ").strip()

        if question.lower() in ("quit", "exit"):
            break
        if not question:
            continue

        try:
            print("\n" + ask_document(text, question) + "\n")
        except (ValueError, RuntimeError) as e:
            print(f"Error: {e}")


if __name__ == "__main__":
    main()