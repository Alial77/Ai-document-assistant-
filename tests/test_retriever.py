import pytest

from document_assistant.retriever import ChunkIndex, tokenize


# ---------- tokenize ----------

def test_tokenize_lowercases():
    assert tokenize("Refund POLICY") == ["refund", "policy"]


def test_tokenize_removes_stop_words():
    assert tokenize("what is the refund policy") == ["refund", "policy"]


def test_tokenize_drops_punctuation():
    assert tokenize("refunds, returns; exchanges!") == ["refunds", "returns", "exchanges"]


def test_tokenize_keeps_numbers_and_apostrophes():
    assert tokenize("30 days don't") == ["30", "days", "don't"]


def test_tokenize_empty_and_stop_only():
    assert tokenize("") == []
    assert tokenize("the and of") == []


def test_tokenize_ignores_non_ascii_letters():
    # Documents a known limitation: the pattern only matches a-z / 0-9 / '
    assert tokenize("مرحبا") == []


# ---------- index construction ----------

def test_index_builds_stats_per_chunk():
    index = ChunkIndex(["apple banana apple", "banana cherry"])

    assert index.counts[0]["apple"] == 2
    assert index.lengths == [3, 2]
    assert index.avg_length == pytest.approx(2.5)


def test_rarer_words_get_higher_idf():
    index = ChunkIndex(["apple banana", "banana cherry", "banana date"])
    assert index.idf["apple"] > index.idf["banana"]


def test_idf_is_always_positive():
    index = ChunkIndex(["same word", "same word", "same word"])
    assert all(value > 0 for value in index.idf.values())


def test_empty_index_builds_without_error():
    index = ChunkIndex([])
    assert index.chunks == []
    assert index.search("anything") == []


# ---------- search: validation ----------

@pytest.mark.parametrize("query", ["", "   ", "\n"])
def test_empty_query_raises(query):
    with pytest.raises(ValueError, match="empty"):
        ChunkIndex(["text"]).search(query)


@pytest.mark.parametrize("top_k", [0, -1])
def test_non_positive_top_k_raises(top_k):
    with pytest.raises(ValueError, match="top_k"):
        ChunkIndex(["text"]).search("text", top_k=top_k)


# ---------- search: behaviour ----------

CHUNKS = [
    "Cats and dogs are common household pets.",
    "The refund policy allows a refund within 30 days of purchase.",
    "Weather today is sunny with light wind.",
    "Shipping takes five business days.",
]


def test_finds_the_relevant_chunk():
    hits = ChunkIndex(CHUNKS).search("refund policy")
    assert [n for n, _ in hits] == [2]
    assert hits[0][1] == CHUNKS[1]


def test_chunk_numbers_are_one_based():
    hits = ChunkIndex(CHUNKS).search("cats")
    assert hits[0][0] == 1


def test_no_match_returns_empty_list():
    assert ChunkIndex(CHUNKS).search("quantum physics") == []


def test_only_stop_words_returns_empty_list():
    assert ChunkIndex(CHUNKS).search("what is the") == []


def test_results_are_in_document_order_not_score_order():
    chunks = [
        "python is mentioned once here among filler words filler words",
        "unrelated content about gardens",
        "python python python python",
    ]
    hits = ChunkIndex(chunks).search("python")
    assert [n for n, _ in hits] == [1, 3]


def test_top_k_limits_results_and_keeps_best():
    chunks = [f"topic filler{i}" for i in range(6)]
    chunks[4] = "topic topic topic topic"
    hits = ChunkIndex(chunks).search("topic", top_k=2)

    assert len(hits) == 2
    assert 5 in [n for n, _ in hits]  # the strongest match (index 4) survives


def test_higher_term_frequency_outranks_lower():
    chunks = ["apple pie", "apple apple apple pie"]
    index = ChunkIndex(chunks + ["other text", "more text", "extra text"])
    hits = index.search("apple", top_k=1)
    assert hits[0][0] == 2


def test_rare_query_word_outweighs_common_one():
    chunks = [
        "common common common",
        "common rareword",
        "common filler",
        "common other",
    ]
    hits = ChunkIndex(chunks).search("common rareword", top_k=1)
    assert hits[0][0] == 2


def test_query_matching_is_case_insensitive():
    assert ChunkIndex(CHUNKS).search("REFUND")[0][0] == 2


def test_repeated_query_words_do_not_change_results():
    index = ChunkIndex(CHUNKS)
    assert index.search("refund") == index.search("refund refund refund")


def test_does_not_match_inflected_forms():
    # Documents the lack of stemming.
    assert ChunkIndex(["refund policy"]).search("refunds") == []