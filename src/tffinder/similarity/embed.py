from __future__ import annotations

import hashlib
from typing import Iterable

from ..utils import normalize_title

EMBED_DIM = 128


def hashed_embedding(text: str, dim: int = EMBED_DIM) -> list[float]:
    normalized = normalize_title(text)
    tokens = normalized.split()
    vector = [0.0] * dim
    if not tokens:
        return vector
    for token in tokens:
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        bucket = int(token_hash, 16) % dim
        vector[bucket] += 1.0
    norm = sum(value * value for value in vector) ** 0.5 or 1.0
    return [value / norm for value in vector]
