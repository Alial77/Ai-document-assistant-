from pathlib import Path
from docx import Document
import pymupdf

def validate(path):
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    if not path.is_file():
        raise ValueError(f"Expected a file: {path}")

    if path.suffix.lower() not in (".txt", ".pdf" , ".docx"):
        raise ValueError(f"Unsupported file extension: {path.suffix}")

def load_document(filename):
    path = Path(filename)
    validate(path)
    return loaders[path.suffix.lower()](path)

def load_text_file(filename):
    path = Path(filename)

    text = path.read_text(encoding="utf-8")

    return {
        "path": str(path),
        "name": path.name,
        "text": text
    }

def load_pdf_file(filename):
    path = Path(filename)
    doc = pymupdf.open(path)
    pages = []

    for page in doc:
        text = page.get_text()
        pages.append(text)
    text = "\n".join(pages)
    doc.close()
    return {
            "path": str(path),
            "name": path.name,
            "text": text
        }
def load_doc_file(filename):
    path = Path(filename)
    pages = []

    doc = Document(filename)

    for page in doc.paragraphs:
        text = page.text
        pages.append(text)
    text ="\n".join(pages)
    return {
                "path": str(path),
                "name": path.name,
                "text": text
            }
    
loaders = {".txt": load_text_file, ".pdf": load_pdf_file, ".docx": load_doc_file}