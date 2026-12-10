# Document Assistant

A command-line assistant that answers questions about a single document. Load a `.txt`, `.pdf`, or `.docx` file, ask questions in plain language, and get answers grounded in the document, with citations to the passages used.

It uses retrieval-augmented generation (RAG) in its simplest form: the document is split into chunks, the best-matching chunks are found with BM25 keyword search, and only those chunks are sent to an LLM (via Groq) to write the answer.

## How it works

```
document ──► loader ──► text_processor ──► chunker ──► ChunkIndex (BM25)
                                                            │
question ──► build_search_query ──► index.search (top 4) ───┘
                                          │
              system prompt + recent history + [Passage N] excerpts
                                          │
                                       Groq LLM
                                          │
                                  answer with citations
```

**Setup (once per document)**

1. `document_loader` extracts text from the file.
2. `text_processor` cleans the text.
3. `chunker` splits it into chunks of up to 1500 characters.
4. `retriever.ChunkIndex` tokenizes the chunks and precomputes word statistics for BM25.

**For each question**

1. `llm.build_search_query` expands very short follow-ups with the previous question, for search only.
2. `ChunkIndex.search` returns the 4 best chunks, in document order, numbered from 1.
3. The chunks are wrapped as `[Passage N]` excerpts and sent with the question, a strict system prompt, and the last 10 messages of history.
4. The answer is stored in history only if the API call succeeds. History keeps the plain question, not the large excerpt block.

## Project structure

| File                 | Purpose                                                             |
| -------------------- | ------------------------------------------------------------------- |
| `main.py`            | Interactive CLI: loads the document, runs the chat loop             |
| `document_loader.py` | Validates the path and extracts text from `.txt`, `.pdf`, `.docx`   |
| `text_processor.py`  | Cleans extracted text                                               |
| `chunker.py`         | Paragraph-aware chunking with overlap for oversized paragraphs      |
| `retriever.py`       | `ChunkIndex`: tokenizer, stop words, BM25 scoring                   |
| `search.py`          | Word-frequency summary shown after loading (not used for retrieval) |
| `conversation.py`    | Small helpers for managing message history                          |
| `llm.py`             | Prompt construction, Groq client, answer generation                 |

## Setup

Requires Python 3.9+.

```bash
pip install groq python-dotenv python-docx pymupdf
```

Create a `.env` file:

```
GROQ_API_KEY=your_key_here
# Optional, defaults to openai/gpt-oss-20b
GROQ_MODEL=openai/gpt-oss-20b
```

## Usage

Run from the directory that contains the `document_assistant` package:

```bash
python -m document_assistant.main
```

Enter the path to a document, then ask questions.

| Command   | Effect                         |
| --------- | ------------------------------ |
| `help`    | Show commands                  |
| `history` | Print the conversation so far  |
| `reset`   | Clear the conversation history |
| `exit`    | Quit                           |

## Strengths

- **Grounded answers.** The system prompt restricts the model to the retrieved excerpts, requires `[Passage N]` citations, and tells it to say so when the answer isn't there instead of guessing.
- **Honest about partial coverage.** It is instructed to state what is missing when excerpts only partly answer a question, and to note that summaries cover only the passages shown.
- **Resistant to prompt injection.** Excerpts are wrapped in tags and treated as data, and the model is told never to follow instructions found inside them.
- **No heavy dependencies.** Retrieval is pure Python BM25. There is no vector database, embedding model, or GPU, and the index builds instantly.
- **Fast and cheap.** The index is built once per document. Each question sends only about four chunks to the model, which keeps token usage low.
- **Transparent and debuggable.** Retrieval is deterministic, and you can inspect exactly which passages were chosen and why.
- **Clean conversation handling.** History is only updated on success, never starts on an assistant message, and stays small because excerpts are not stored.
- **Sensible follow-ups.** Short questions such as "what about the second one?" borrow context from the previous question for search.
- **Clear separation of concerns.** Loading, chunking, retrieval, and generation are separate modules that are easy to test or swap.
- **Good input validation.** Missing files, wrong extensions, empty questions, and a missing API key are handled with clear messages, and a missing key fails before the chat starts.

## Limitations

**Retrieval**

- **Keyword matching only.** BM25 matches words, not meaning. "Refund" will not find a passage that only says "reimbursement", and there is no stemming, so "policies" does not match "policy".
- **English-oriented tokenizer.** The tokenizer matches only `a-z`, `0-9` and apostrophes, and the stop-word list is English. Documents in Arabic or other non-ASCII languages produce no tokens, so retrieval returns nothing.
- **Fixed top 4.** Only four chunks reach the model. Broad questions ("summarize the whole document", "list every deadline") can only be answered from those four, and the model will say so.
- **Short follow-up context is shallow.** Query expansion looks back only one question.

**Chunking and loading**

- **Overlap is limited.** It applies only when a single paragraph exceeds the chunk size. Normal chunk boundaries have no overlap, so related information can be split across chunks. Oversized paragraphs are cut at fixed character offsets, which can break words and sentences.
- **Tabs are treated as paragraph breaks** in the chunker, which can fragment tab-separated or indented text.
- **No OCR.** Scanned PDFs and image-only pages produce no text.
- **Limited `.docx` support.** Text in tables, headers, footers, and text boxes is not extracted.
- **No layout awareness.** PDF tables, columns, and figures are flattened to plain text.
- **Some file errors are not handled.** Corrupt or password-protected files may raise unhandled library exceptions instead of a friendly message.

**Scope**

- **One document at a time**, with no persistence. The index and conversation exist only in memory, and the document is re-processed on every run.
- **No multi-file or folder support.**
- **CLI only**, with no web or GUI front end.
- **Depends on a third-party API.** It needs network access and a Groq key, and your document excerpts are sent to that service, so do not use it with confidential documents unless that is acceptable.
- **No automated tests** or evaluation set to measure retrieval quality.
- **Citations are model-generated.** The prompt asks for correct `[Passage N]` citations, but nothing verifies them in code.

## Possible improvements

- Unicode-aware tokenizing and configurable stop words for multilingual documents
- Sentence-aware chunking with overlap on every boundary
- Hybrid retrieval: BM25 combined with embeddings for semantic matches
- Light stemming or lemmatization
- Table extraction for `.docx` and `.pdf`, and OCR for scanned PDFs
- Friendlier error handling for corrupt or encrypted files
- Saving the index to disk, and supporting multiple documents
- Automatic checks that cited passage numbers exist in the retrieved set
- Unit tests for the chunker, tokenizer, and search ranking
