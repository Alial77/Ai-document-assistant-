import pytest

from document_assistant.chunker import chunk_text


# ---------- argument validation ----------

@pytest.mark.parametrize("size", [0, -1, -100])
def test_non_positive_chunk_size_raises(size):
    with pytest.raises(ValueError, match="chunk_size"):
        chunk_text("hello", chunk_size=size)


@pytest.mark.parametrize("overlap", [-1, 100, 150])
def test_invalid_overlap_raises(overlap):
    with pytest.raises(ValueError, match="overlap"):
        chunk_text("hello", chunk_size=100, overlap=overlap)


# ---------- empty / small input ----------

@pytest.mark.parametrize("text", ["", "   ", "\n\n\n", "\t\t", " \n \n "])
def test_empty_or_whitespace_returns_no_chunks(text):
    assert chunk_text(text) == []


def test_short_text_is_a_single_chunk():
    assert chunk_text("Hello world") == ["Hello world"]


def test_surrounding_whitespace_is_stripped():
    assert chunk_text("  \n Hello world \n  ") == ["Hello world"]


# ---------- paragraph packing ----------

def test_small_paragraphs_are_packed_into_one_chunk():
    text = "First paragraph.\n\nSecond paragraph.\n\nThird paragraph."
    assert chunk_text(text, chunk_size=500) == [
        "First paragraph.\n\nSecond paragraph.\n\nThird paragraph."
    ]


def test_paragraphs_split_when_limit_reached():
    a, b = "a" * 60, "b" * 60
    chunks = chunk_text(f"{a}\n\n{b}", chunk_size=100, overlap=10)
    assert chunks == [a, b]


def test_exact_fit_is_packed_together():
    # 40 + 2 (separator) + 58 == 100 -> still fits
    a, b = "a" * 40, "b" * 58
    chunks = chunk_text(f"{a}\n\n{b}", chunk_size=100, overlap=10)
    assert chunks == [f"{a}\n\n{b}"]


def test_one_char_over_limit_is_split():
    a, b = "a" * 40, "b" * 59
    chunks = chunk_text(f"{a}\n\n{b}", chunk_size=100, overlap=10)
    assert chunks == [a, b]


def test_blank_lines_with_spaces_still_split_paragraphs():
    chunks = chunk_text("one\n   \ntwo", chunk_size=4, overlap=1)
    assert chunks == ["one", "two"]


def test_single_newline_does_not_split_paragraph():
    assert chunk_text("line one\nline two") == ["line one\nline two"]


def test_tabs_are_treated_as_paragraph_breaks():
    # Documents current behaviour: every run of tabs acts as a separator.
    chunks = chunk_text("col1\tcol2", chunk_size=5, overlap=1)
    assert chunks == ["col1", "col2"]


# ---------- oversized paragraphs ----------

def test_oversized_paragraph_is_sliced_with_overlap():
    text = "".join(str(i % 10) for i in range(250))
    chunks = chunk_text(text, chunk_size=100, overlap=20)

    assert chunks[0] == text[0:100]
    assert chunks[1] == text[80:180]
    assert chunks[2] == text[160:260]
    # consecutive slices share exactly `overlap` characters
    assert chunks[0][-20:] == chunks[1][:20]
    assert chunks[1][-20:] == chunks[2][:20]


def test_oversized_paragraph_chunks_never_exceed_limit():
    chunks = chunk_text("x" * 1000, chunk_size=100, overlap=10)
    assert chunks and all(len(c) <= 100 for c in chunks)


def test_oversized_paragraph_flushes_pending_chunk_first():
    small = "small paragraph"
    big = "y" * 250
    chunks = chunk_text(f"{small}\n\n{big}", chunk_size=100, overlap=0)

    assert chunks[0] == small
    assert chunks[1:] == [big[0:100], big[100:200], big[200:250]]


def test_content_after_oversized_paragraph_starts_new_chunk():
    big = "y" * 150
    tail = "tail paragraph"
    chunks = chunk_text(f"{big}\n\n{tail}", chunk_size=100, overlap=0)
    assert chunks[-1] == tail


def test_zero_overlap_slices_do_not_repeat_text():
    text = "".join(chr(97 + i % 26) for i in range(300))
    chunks = chunk_text(text, chunk_size=100, overlap=0)
    assert "".join(chunks) == text


# ---------- general invariants ----------

def test_no_text_is_lost_for_normal_paragraphs():
    paragraphs = [f"Paragraph number {i} with some words." for i in range(30)]
    chunks = chunk_text("\n\n".join(paragraphs), chunk_size=200, overlap=20)

    joined = "\n\n".join(chunks)
    for p in paragraphs:
        assert p in joined


def test_all_chunks_respect_chunk_size():
    paragraphs = [("word " * n).strip() for n in (5, 40, 90, 10, 200, 3)]
    chunks = chunk_text("\n\n".join(paragraphs), chunk_size=150, overlap=15)
    assert all(len(c) <= 150 for c in chunks)


def test_default_arguments_work():
    chunks = chunk_text("word " * 2000)
    assert len(chunks) > 1
    assert all(len(c) <= 1500 for c in chunks)