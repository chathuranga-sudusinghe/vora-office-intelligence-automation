"""FastAPI authentication routes backed by opaque server-side sessions."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, NoReturn

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from vora_oiap.api.dependencies import (
    AUTHENTICATION_REQUIRED_MESSAGE,
    CSRF_HEADER_NAME,
    CurrentSessionContext,
    get_authentication_service,
    get_csrf_validated_session,
    get_current_session,
    get_optional_current_session,
    get_origin_validated_session,
    get_request_settings,
    get_session,
    require_csrf,
)
from vora_oiap.core.config import Settings
from vora_oiap.core.rate_limit import enforce_login_rate_limit
from vora_oiap.schemas.auth import (
    ChangePasswordRequest,
    CurrentUserResponse,
    LoginRequest,
)
from vora_oiap.services.authentication import (
    AuthenticatedSession,
    AuthenticationFailure,
    AuthenticationService,
    InvalidSessionError,
    RotatedCsrfToken,
)

router = APIRouter(prefix="/auth", tags=["authentication"])

GENERIC_AUTH_FAILURE_MESSAGE = "Authentication failed."


def _set_auth_cookies(
    *,
    response: Response,
    settings: Settings,
    authenticated: AuthenticatedSession,
) -> None:
    response.set_cookie(
        key=settings.auth_session_cookie_name,
        value=authenticated.session_token,
        max_age=settings.session_absolute_ttl_seconds,
        path="/",
        secure=settings.effective_auth_cookie_secure,
        httponly=True,
        samesite=settings.auth_cookie_samesite,
    )
    # The React client keeps this synchronizer token in memory and echoes it.
    # Its server-side session stores only a SHA-256 digest.
    response.headers[CSRF_HEADER_NAME] = authenticated.csrf_token


def _clear_auth_cookies(*, response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=settings.auth_session_cookie_name,
        path="/",
        secure=settings.effective_auth_cookie_secure,
        httponly=True,
        samesite=settings.auth_cookie_samesite,
    )


def _raise_authentication_failure(session: Session) -> NoReturn:
    """Save the failed-attempt state, then return the generic 401.

    The request transaction rolls back on every exception, so the state must be
    committed before the exception is raised.
    """
    session.commit()
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=GENERIC_AUTH_FAILURE_MESSAGE,
    )


@router.post(
    "/login",
    response_model=CurrentUserResponse,
    dependencies=[Depends(enforce_login_rate_limit)],
)
def login(
    payload: LoginRequest,
    response: Response,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_request_settings)],
    authentication: Annotated[
        AuthenticationService,
        Depends(get_authentication_service),
    ],
) -> CurrentUserResponse:
    """Authenticate locally and start one opaque browser session."""
    try:
        result = authentication.authenticate(
            tenant_id=payload.tenant_id,
            normalized_email=payload.email,
            plaintext_password=payload.password.get_secret_value(),
            now=datetime.now(UTC),
        )
    except InvalidSessionError:
        # The account changed during sign-in, so nothing is saved.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=GENERIC_AUTH_FAILURE_MESSAGE,
        ) from None
    if isinstance(result, AuthenticationFailure):
        _raise_authentication_failure(session)
    _set_auth_cookies(response=response, settings=settings, authenticated=result)
    return CurrentUserResponse.from_principal(result.principal)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_request_settings)],
    authentication: Annotated[
        AuthenticationService,
        Depends(get_authentication_service),
    ],
    context: Annotated[
        CurrentSessionContext | None,
        Depends(get_optional_current_session),
    ],
) -> None:
    """Revoke a live session and always clear its browser cookies."""
    if context is not None:
        require_csrf(request=request, settings=settings, context=context)
        authentication.logout(
            raw_session_token=context.raw_session_token,
            now=datetime.now(UTC),
        )
    _clear_auth_cookies(response=response, settings=settings)


@router.post("/csrf", status_code=status.HTTP_204_NO_CONTENT)
def rotate_csrf_token(
    response: Response,
    authentication: Annotated[
        AuthenticationService,
        Depends(get_authentication_service),
    ],
    context: Annotated[
        CurrentSessionContext,
        Depends(get_origin_validated_session),
    ],
) -> None:
    """Issue a fresh in-memory CSRF token for an authenticated session."""
    try:
        rotated: RotatedCsrfToken = authentication.rotate_csrf_token(
            raw_session_token=context.raw_session_token,
            now=datetime.now(UTC),
        )
    except InvalidSessionError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=AUTHENTICATION_REQUIRED_MESSAGE,
        ) from None
    response.headers[CSRF_HEADER_NAME] = rotated.csrf_token
    response.headers["Cache-Control"] = "no-store"


@router.get("/me", response_model=CurrentUserResponse)
def me(
    context: Annotated[CurrentSessionContext, Depends(get_current_session)],
) -> CurrentUserResponse:
    """Return only the server-resolved current principal."""
    return CurrentUserResponse.from_principal(context.resolved.principal)


@router.post("/change-password", response_model=CurrentUserResponse)
def change_password(
    payload: ChangePasswordRequest,
    response: Response,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_request_settings)],
    authentication: Annotated[
        AuthenticationService,
        Depends(get_authentication_service),
    ],
    context: Annotated[CurrentSessionContext, Depends(get_csrf_validated_session)],
) -> CurrentUserResponse:
    """Change the credential, revoke old sessions, and rotate browser tokens."""
    try:
        result = authentication.change_password(
            raw_session_token=context.raw_session_token,
            current_password=payload.current_password.get_secret_value(),
            new_password=payload.new_password.get_secret_value(),
            now=datetime.now(UTC),
        )
    except InvalidSessionError:
        # The account, credential or session changed during the operation, so the
        # password change is not saved.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=GENERIC_AUTH_FAILURE_MESSAGE,
        ) from None
    if isinstance(result, AuthenticationFailure):
        _raise_authentication_failure(session)
    _set_auth_cookies(response=response, settings=settings, authenticated=result)
    return CurrentUserResponse.from_principal(result.principal)
