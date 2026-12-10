import math
import re
from collections import Counter

TOKEN = re.compile(r"[a-z0-9']+")

STOP_WORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been",
    "and", "or", "but", "in", "on", "at", "to", "of", "for", "with", "by",
    "it", "this", "that", "these", "those",
    "what", "which", "who", "whom", "how", "when", "where", "why",
    "does", "do", "did", "can", "could", "should", "would",
    "my", "your", "about", "say", "tell", "me", "i", "you",
}

K1 = 1.5  
B = 0.75 


def tokenize(text):
    return [w for w in TOKEN.findall(text.lower()) if w not in STOP_WORDS]


class ChunkIndex:
    """Built once when the document loads, reused for every question."""

    def __init__(self, chunks):
        self.chunks = chunks
        self.counts = [Counter(tokenize(c)) for c in chunks]
        self.lengths = [sum(c.values()) for c in self.counts]
        self.avg_length = (sum(self.lengths) / len(chunks)) if chunks else 1

        doc_freq = Counter()
        for counts in self.counts:
            doc_freq.update(counts.keys())

        n = len(chunks)
        self.idf = {
            word: math.log(1 + (n - df + 0.5) / (df + 0.5))
            for word, df in doc_freq.items()
        }

    def search(self, question, top_k=4):
        """Return up to top_k (chunk_number, text) pairs in document order.
        Chunk numbers start at 1. Returns [] if nothing matches."""
        if not question.strip():
            raise ValueError("Question cannot be empty.")
        if top_k <= 0:
            raise ValueError("top_k must be positive.")

        query_words = set(tokenize(question))
        if not query_words:
            return []

        scored = []
        for i, counts in enumerate(self.counts):
            score = 0.0
            length_ratio = self.lengths[i] / self.avg_length if self.avg_length else 1
            for word in query_words:
                freq = counts.get(word, 0)
                if freq:
                    norm = freq + K1 * (1 - B + B * length_ratio)
                    score += self.idf[word] * freq * (K1 + 1) / norm
            if score > 0:
                scored.append((score, i))

        best = sorted(scored, reverse=True)[:top_k]
        best.sort(key=lambda item: item[1]) 
        return [(i + 1, self.chunks[i]) for _, i in best]