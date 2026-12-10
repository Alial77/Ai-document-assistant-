import string


def search_text(text , n=0):
    stop_words = {
        "the", "a", "an", "is", "are", "was", "were",
        "and", "or", "but", "in", "on", "at", "to",
        "of", "for", "with", "by", "it", "this"
    }

    punctuation = string.punctuation.replace("'", "")
    table = str.maketrans("", "", punctuation)

    text = text.translate(table).lower().split()

    words = {}
    link = []

    for word in text:
        if word in stop_words:
            continue

        if word not in words:
            words[word] = 1
        else:
            words[word] += 1

    for word , count in words.items():
        link.append((word , count))

    link.sort(key=lambda x: x[1], reverse=True)

    return link
