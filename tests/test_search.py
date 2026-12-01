from document_assistant.search import search_text


def test_stop_words_are_removed():
    assert search_text("The cat and the dog and the cat") == [
        ("cat", 2),
        ("dog", 1),
    ]


def test_words_are_case_insensitive():
    assert search_text("Cat cat CAT") == [("cat", 3)]


def test_punctuation_is_ignored():
    assert search_text("cat, cat. cat!") == [("cat", 3)]


def test_sentence_boundary_separates_words():
    assert search_text("end.Start") == [
        ("end", 1),
        ("start", 1),
    ]


def test_apostrophes_are_preserved():
    assert search_text("don't don't") == [("don't", 2)]


def test_n_limits_results():
    text = "apple banana cherry date elderberry"

    assert len(search_text(text, n=2)) == 2


def test_ties_are_sorted_alphabetically():
    assert search_text("banana apple") == [
        ("apple", 1),
        ("banana", 1),
    ]


def test_empty_text_returns_empty_list():
    assert search_text("") == []


def test_only_stop_words_returns_empty_list():
    assert search_text("the and is a") == []