from document_assistant.search import search_text


def as_dict(text):
    return dict(search_text(text))


def test_counts_words():
    assert as_dict("apple banana apple") == {"apple": 2, "banana": 1}


def test_is_case_insensitive():
    assert as_dict("Apple APPLE apple") == {"apple": 3}


def test_removes_stop_words():
    result = as_dict("the cat and the dog are in the house")
    for stop in ("the", "and", "are", "in"):
        assert stop not in result
    assert set(result) == {"cat", "dog", "house"}


def test_strips_punctuation():
    assert as_dict("Hello, world! Hello.") == {"hello": 2, "world": 1}


def test_keeps_apostrophes():
    assert "don't" in as_dict("Don't stop")


def test_hyphens_are_removed_and_words_merge():
    # Documents current behaviour: punctuation (including '-') is deleted.
    assert "wellknown" in as_dict("a well-known fact")


def test_sorted_by_count_descending():
    result = search_text("alpha beta beta gamma gamma gamma delta delta delta delta")
    counts = [count for _, count in result]
    assert counts == sorted(counts, reverse=True)
    assert result[0] == ("delta", 4)


def test_ties_keep_first_seen_order():
    result = search_text("zebra apple mango")
    assert [w for w, _ in result] == ["zebra", "apple", "mango"]


def test_empty_text_returns_empty_list():
    assert search_text("") == []


def test_only_stop_words_returns_empty_list():
    assert search_text("the and of the") == []


def test_returns_list_of_tuples():
    result = search_text("hello world")
    assert isinstance(result, list)
    assert all(isinstance(item, tuple) and len(item) == 2 for item in result)