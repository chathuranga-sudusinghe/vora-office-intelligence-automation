"""Embedding persistence contract without provider or retrieval behavior."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID


class EmbeddingRepository(Protocol):
    def add_embedding(
        self,
        *,
        chunk_id: UUID,
        embedding_set_id: UUID,
        values: Sequence[float],
    ) -> UUID: ...
