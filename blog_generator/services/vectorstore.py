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


def rank_chunks(chunks, query, top_k=5):
    """Rank an iterable of chunks by hybrid (vector + lexical) score."""
    chunks = list(chunks)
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
    return scored[:top_k]


def ranked_search(video, query, top_k=5):
    """Return ``[(score, chunk)]`` for the video's best-matching chunks."""
    return rank_chunks(list(video.chunks.all()), query, top_k=top_k)


def search(video, query, top_k=5):
    """Return the video's best-matching chunks."""
    return [chunk for _score, chunk in ranked_search(video, query, top_k=top_k)]
