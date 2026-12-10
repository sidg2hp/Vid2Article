"""Text embeddings.

Uses a local Ollama server when available, and a deterministic hashing
embedder otherwise so the app (and its tests) work without a running model.
"""

import hashlib
import math

from django.conf import settings

from . import ai

EMBEDDING_DIM = 384


def hash_embedding(text, dim=EMBEDDING_DIM):
    """Deterministic, normalized pseudo-embedding derived from a hash.

    Not semantically meaningful, but stable across calls and cheap. Used as a
    fallback when no embedding model is reachable.
    """
    data = (text or "").encode("utf-8")
    values = []
    counter = 0
    while len(values) < dim:
        digest = hashlib.blake2b(
            data + counter.to_bytes(4, "little"),
            digest_size=32,
        ).digest()
        for offset in range(0, len(digest), 4):
            if len(values) >= dim:
                break
            chunk = int.from_bytes(digest[offset:offset + 4], "little", signed=True)
            values.append(chunk / float(2 ** 31))
        counter += 1

    norm = math.sqrt(sum(v * v for v in values)) or 1.0
    return [v / norm for v in values]


def cosine_similarity(a, b):
    """Cosine similarity of two vectors; 0.0 when they are not comparable."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for x, y in zip(a, b):
        dot += x * y
        norm_a += x * x
        norm_b += y * y
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (math.sqrt(norm_a) * math.sqrt(norm_b))


def _ollama_embed(text):
    host = settings.OLLAMA_HOST.rstrip("/")
    response = requests.post(
        f"{host}/api/embeddings",
        json={"model": settings.OLLAMA_EMBED_MODEL, "prompt": text},
        timeout=30,
    )
    response.raise_for_status()
    embedding = response.json().get("embedding")
    if not embedding:
        raise ValueError("Ollama returned no embedding")
    return list(embedding)


def embed_texts(texts):
    """Embed a list of strings, falling back to hashing if Ollama is absent."""
    if not texts:
        return []
    if not ai.server_available():
        return [hash_embedding(text) for text in texts]
    try:
        return [_ollama_embed(text) for text in texts]
    except Exception:
        return [hash_embedding(text) for text in texts]
