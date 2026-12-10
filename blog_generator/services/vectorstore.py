"""Retrieve the transcript chunks most relevant to a query."""

import re

from . import embeddings


def _tokens(text):
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))


def lexical_similarity(query, text):
    """Jaccard overlap of token sets, used as a vector-free fallback."""
    query_tokens = _tokens(query)
    text_tokens = _tokens(text)
    if not query_tokens or not text_tokens:
        return 0.0
    return len(query_tokens & text_tokens) / len(query_tokens | text_tokens)


def search(video, query, top_k=5):
    """Return up to ``top_k`` chunks ranked by hybrid (vector + lexical) score.

    When the query and stored embeddings live in different vector spaces
    (e.g. Ollama was available at index time but not at query time) the score
    degrades to lexical overlap instead of silently returning nothing.
    """
    chunks = list(video.chunks.all())
    if not chunks:
        return []

    query_vector = embeddings.embed_texts([query])[0]
    scored = []
    for chunk in chunks:
        stored = chunk.embedding or []
        lexical = lexical_similarity(query, chunk.text)
        if stored and len(stored) == len(query_vector):
            score = 0.65 * embeddings.cosine_similarity(query_vector, stored) + 0.35 * lexical
        else:
            score = lexical
        scored.append((score, chunk))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [chunk for _score, chunk in scored[:top_k]]
