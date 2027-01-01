"""FastAPI dependency wiring for application HTTP endpoints.

Dependencies only build collaborators. Retrieval, prompting, ranking,
embedding, and answer generation stay in the services layer.
"""

from __future__ import annotations

import secrets
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from vora_oiap.core.config import Settings
from vora_oiap.core.database import session_scope
from vora_oiap.core.logging import get_logger
from vora_oiap.providers.embeddings import EmbeddingProvider
from vora_oiap.providers.llm import LLMProvider
from vora_oiap.providers.openai_embeddings import (
    OpenAIEmbeddingError,
    openai_embedding_provider_from_settings,
)
from vora_oiap.providers.openai_llm import (
    OpenAILLMError,
    openai_llm_provider_from_settings,
)
from vora_oiap.repositories.embeddings import EmbeddingRepository
from vora_oiap.repositories.postgres.embeddings import PostgresEmbeddingRepository
from vora_oiap.repositories.postgres.identity import PostgresIdentityRepository
from vora_oiap.repositories.postgres.sessions import PostgresSessionRepository
from vora_oiap.services.authentication import (
    AuthenticationPolicy,
    AuthenticationService,
    InvalidSessionError,
    ResolvedPrincipal,
)
from vora_oiap.services.passwords import Argon2idPasswordHasher, PasswordHasher
from vora_oiap.services.tokens import SecureOpaqueTokenIssuer, hash_csrf_token

logger = get_logger("api.dependencies")

PROVIDER_UNAVAILABLE_MESSAGE = "The answering service is not configured."
AUTHENTICATION_REQUIRED_MESSAGE = "Authentication required."
CSRF_FAILURE_MESSAGE = "CSRF validation failed."
CSRF_HEADER_NAME = "X-CSRF-Token"


@dataclass(frozen=True, slots=True)
class CurrentSessionContext:
    """Raw request token paired with server-resolved session state."""

    raw_session_token: str
    resolved: ResolvedPrincipal


@dataclass(frozen=True, slots=True)
class AuthenticationComponents:
    """Process-wide stateless authentication collaborators."""

    password_hasher: PasswordHasher
    token_issuer: SecureOpaqueTokenIssuer
    dummy_password_hash: str


@lru_cache(maxsize=1)
def get_authentication_components() -> AuthenticationComponents:
    """Build expensive stateless authentication collaborators once."""
    password_hasher = Argon2idPasswordHasher()
    return AuthenticationComponents(
        password_hasher=password_hasher,
        token_issuer=SecureOpaqueTokenIssuer(),
        dummy_password_hash=password_hasher.hash_password("oiap-noncredential-timing-input"),
    )


def get_request_settings(request: Request) -> Settings:
    """Return the settings the application was composed with."""
    settings: Settings = request.app.state.settings
    return settings


def get_session(request: Request) -> Iterator[Session]:
    """Yield one transactional session per request."""
    with session_scope(request.app.state.session_factory) as session:
        yield session


def get_embedding_repository(
    session: Annotated[Session, Depends(get_session)],
) -> EmbeddingRepository:
    """Bind the pgvector repository to this request's session."""
    return PostgresEmbeddingRepository(session)


def get_authentication_service(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_request_settings)],
) -> AuthenticationService:
    """Bind both authentication repositories to one request transaction."""
    components = get_authentication_components()
    return AuthenticationService(
        identities=PostgresIdentityRepository(session),
        sessions=PostgresSessionRepository(session),
        password_hasher=components.password_hasher,
        token_issuer=components.token_issuer,
        policy=AuthenticationPolicy.from_settings(settings),
        dummy_password_hash=components.dummy_password_hash,
    )


def _resolve_session_context(
    *,
    request: Request,
    session: Session,
    settings: Settings,
    authentication: AuthenticationService,
) -> CurrentSessionContext | None:
    raw_session_token = request.cookies.get(settings.auth_session_cookie_name)
    if not raw_session_token:
        return None
    try:
        resolved = authentication.resolve_current_principal(
            raw_session_token=raw_session_token,
            now=datetime.now(UTC),
        )
    except InvalidSessionError:
        return None
    # Save the activity time now. This releases the session row, so the request
    # does not hold it while it waits for other locks.
    session.commit()
    return CurrentSessionContext(
        raw_session_token=raw_session_token,
        resolved=resolved,
    )


def get_optional_current_session(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_request_settings)],
    authentication: Annotated[
        AuthenticationService,
        Depends(get_authentication_service),
    ],
) -> CurrentSessionContext | None:
    """Resolve a live session when present without exposing invalid-token detail."""
    return _resolve_session_context(
        request=request,
        session=session,
        settings=settings,
        authentication=authentication,
    )


def get_current_session(
    context: Annotated[
        CurrentSessionContext | None,
        Depends(get_optional_current_session),
    ],
) -> CurrentSessionContext:
    """Require a live, server-resolved session."""
    if context is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=AUTHENTICATION_REQUIRED_MESSAGE,
        )
    return context


def require_trusted_origin(*, request: Request, settings: Settings) -> None:
    """Require an allowed Origin or Referer for cookie-authenticated writes."""
    if not _is_trusted_request_origin(request, settings):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=CSRF_FAILURE_MESSAGE,
        )


def require_csrf(
    *,
    request: Request,
    settings: Settings,
    context: CurrentSessionContext,
) -> None:
    """Validate the in-memory synchronizer token and browser origin."""
    header_token = request.headers.get(CSRF_HEADER_NAME)
    if header_token is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=CSRF_FAILURE_MESSAGE,
        )

    presented_hash = hash_csrf_token(header_token)
    server_hash_matches = secrets.compare_digest(
        presented_hash.digest,
        context.resolved.session.csrf_token_hash.digest,
    )
    if not server_hash_matches:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=CSRF_FAILURE_MESSAGE,
        )

    require_trusted_origin(request=request, settings=settings)


def _is_trusted_request_origin(request: Request, settings: Settings) -> bool:
    """Enforce the configured CORS origins as the auth origin allowlist."""
    presented_origin = request.headers.get("Origin")
    if presented_origin is None:
        referer = request.headers.get("Referer")
        if referer is None:
            return settings.app_env in {"development", "test"}
        parsed = urlsplit(referer)
        presented_origin = f"{parsed.scheme}://{parsed.netloc}"
    return presented_origin.rstrip("/") in settings.auth_trusted_origins


def get_origin_validated_session(
    request: Request,
    settings: Annotated[Settings, Depends(get_request_settings)],
    context: Annotated[CurrentSessionContext, Depends(get_current_session)],
) -> CurrentSessionContext:
    """Require authentication and trusted origin without a prior CSRF token."""
    require_trusted_origin(request=request, settings=settings)
    return context


def get_csrf_validated_session(
    request: Request,
    settings: Annotated[Settings, Depends(get_request_settings)],
    context: Annotated[CurrentSessionContext, Depends(get_current_session)],
) -> CurrentSessionContext:
    """Require both an authenticated session and its CSRF proof."""
    require_csrf(request=request, settings=settings, context=context)
    return context


def get_embedding_provider(request: Request) -> EmbeddingProvider:
    """Return the process-wide embedding provider, building it on first use.

    Construction is deferred so the application still starts without a
    credential; only requests that need a provider fail. The built provider is
    cached on application state because each one owns an HTTP client.
    """
    cached: EmbeddingProvider | None = getattr(request.app.state, "embedding_provider", None)
    if cached is not None:
        return cached

    try:
        provider = openai_embedding_provider_from_settings(get_request_settings(request))
    except OpenAIEmbeddingError as error:
        logger.error(
            "Embedding provider unavailable",
            extra={"failure_code": error.code.value},
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=PROVIDER_UNAVAILABLE_MESSAGE,
        ) from error

    request.app.state.embedding_provider = provider
    return provider


def get_llm_provider(request: Request) -> LLMProvider:
    """Return the process-wide language model provider, building it on first use."""
    cached: LLMProvider | None = getattr(request.app.state, "llm_provider", None)
    if cached is not None:
        return cached

    try:
        provider = openai_llm_provider_from_settings(get_request_settings(request))
    except OpenAILLMError as error:
        logger.error(
            "Language model provider unavailable",
            extra={"failure_code": error.code.value},
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=PROVIDER_UNAVAILABLE_MESSAGE,
        ) from error

    request.app.state.llm_provider = provider
    return provider
