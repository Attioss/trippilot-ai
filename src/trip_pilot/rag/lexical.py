"""Small in-memory BM25 index for the existing attributed chunks; no extra service."""

import math
import re
import unicodedata
from collections import Counter, defaultdict

STOP = frozenset(
    "a an and are as at be by can do does for from have how i in is it me of on or should that the their these this to what when where which with would you your budapest".split()
)


def terms(text: str) -> list[str]:
    text = "".join(
        c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c)
    )
    result = []
    for word in re.findall(r"[a-z0-9]+", text):
        if word in STOP:
            continue
        if len(word) > 4 and word.endswith("s"):
            word = word[:-1]
        result.append(word)
    return result


class LexicalIndex:
    def __init__(self, texts: list[str]) -> None:
        self.lengths = []
        self.postings: dict[str, list[tuple[int, int]]] = defaultdict(list)
        for position, text in enumerate(texts):
            tokens = terms(text)
            self.lengths.append(len(tokens))
            for token, count in Counter(tokens).items():
                self.postings[token].append((position, count))
        self.average_length = sum(self.lengths) / max(1, len(texts)) or 1

    def rank(self, query: str, eligible: set[int]) -> list[int]:
        scores: dict[int, float] = defaultdict(float)
        for token in set(terms(query)):
            postings = self.postings.get(token, [])
            inverse = math.log(
                1 + (len(self.lengths) - len(postings) + 0.5) / (len(postings) + 0.5)
            )
            for position, frequency in postings:
                if position in eligible:
                    scale = 1.2 * (0.25 + 0.75 * self.lengths[position] / self.average_length)
                    scores[position] += inverse * frequency * 2.2 / (frequency + scale)
        return sorted(scores, key=lambda position: (-scores[position], position))


def fuse(semantic: list[int], lexical: list[int], limit: int = 40) -> list[int]:
    scores: dict[int, float] = defaultdict(float)
    for ranking in (semantic[:limit], lexical[:limit]):
        for rank, position in enumerate(ranking, 1):
            scores[position] += 1 / (60 + rank)
    return sorted(scores, key=lambda position: (-scores[position], position))
