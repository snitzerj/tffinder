from __future__ import annotations

from typing import Any, Sequence

from sqlalchemy import JSON, TypeDecorator

try:  # pragma: no cover - optional dependency behavior
    from pgvector.sqlalchemy import Vector as PGVector
except Exception:  # pragma: no cover - fall back when extension unavailable
    PGVector = None  # type: ignore[assignment]


class Embedding(TypeDecorator):
    """Vector type that stores pgvector on Postgres and JSON elsewhere."""

    cache_ok = True
    impl = JSON

    def __init__(self, dim: int):
        super().__init__()
        self.dim = dim

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql" and PGVector is not None:
            return dialect.type_descriptor(PGVector(self.dim))
        return dialect.type_descriptor(JSON())

    def process_bind_param(self, value: Sequence[float] | None, dialect):
        if value is None:
            return None
        if dialect.name == "postgresql" and PGVector is not None:
            return list(value)
        return list(value)

    def process_result_value(self, value: Any, dialect):
        if value is None:
            return None
        if dialect.name == "postgresql" and PGVector is not None:
            return list(value)
        return list(value)
