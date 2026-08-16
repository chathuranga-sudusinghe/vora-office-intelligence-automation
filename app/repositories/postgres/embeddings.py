"""PostgreSQL persistence checks for provider-neutral embedding values."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.documents import ChunkModel, EmbeddingModel, EmbeddingSetModel


class EmbeddingCompatibilityError(ValueError):
    """Raised when an embedding cannot belong to the requested set."""


class PostgresEmbeddingRepository:
    """Persist vectors only after deterministic dimension and ownership checks."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add_embedding(
        self,
        *,
        chunk_id: UUID,
        embedding_set_id: UUID,
        values: Sequence[float],
    ) -> UUID:
        chunk = self._session.get(ChunkModel, chunk_id)
        embedding_set = self._session.get(EmbeddingSetModel, embedding_set_id)
        if chunk is None or embedding_set is None:
            raise EmbeddingCompatibilityError("Chunk or embedding set does not exist")
        if chunk.document_version_id != embedding_set.document_version_id:
            raise EmbeddingCompatibilityError(
                "Chunk and embedding set must belong to the same document version"
            )
        if len(values) != embedding_set.dimension:
            raise EmbeddingCompatibilityError(
                "Embedding dimension does not match the embedding set"
            )

        model = EmbeddingModel(
            chunk_id=chunk_id,
            embedding_set_id=embedding_set_id,
            embedding=[float(value) for value in values],
        )
        self._session.add(model)
        self._session.flush()
        return model.id
