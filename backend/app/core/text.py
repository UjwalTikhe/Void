from __future__ import annotations

import re

_WORDISH = re.compile(r"[^a-z0-9]+")


def normalise(text: str) -> str:
    """Lowercase and collapse separators so 'Order Date' matches 'order_date'."""
    return _WORDISH.sub(" ", str(text).lower()).strip()


# Words that carry no retrieval signal. Left in, they let a long generic
# passage outscore a short one that actually contains the term being asked about.
STOPWORDS = frozenset({
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being", "to",
    "of", "for", "in", "on", "with", "and", "or", "how", "what", "which",
    "why", "when", "where", "who", "do", "does", "did", "i", "my", "me", "we",
    "our", "you", "your", "it", "its", "this", "that", "these", "those", "as",
    "at", "by", "from", "should", "can", "could", "would", "will", "shall",
    "may", "might", "use", "using", "deal", "handle", "need", "want", "like",
    "about", "into", "there", "here", "then", "than", "so", "if", "but", "not",
    "no", "yes", "am", "have", "has", "had", "having", "get", "got", "give",
})


def keywords(text: str) -> list[str]:
    """Content words only, for lexical matching."""
    return [word for word in normalise(text).split() if word not in STOPWORDS]