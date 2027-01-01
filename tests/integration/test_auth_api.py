"""HTTP contract tests for opaque-session authentication routes."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy.orm import Session

from vora_oiap.api.dependencies import get_authentication_service, get_session
from vora_oiap.core.config import Settings
from vora_oiap.domain.identity import (
    AccountStatus,
    CsrfTokenHash,
    PermissionKey,
    Principal,
    RoleKey,
    SessionRecord,
    UserIdentity,
)
from vora_oiap.main import create_app
from vora_oiap.services.authentication import (
    AuthenticatedSession,
    AuthenticationFailure,
    InvalidSessionError,
    ResolvedPrincipal,
    RotatedCsrfToken,
)
from vora_oiap.services.tokens import hash_csrf_token, hash_session_token

AUTH_PATH = "/api/v1/auth"
TENANT_ID = UUID("10000000-0000-0000-0000-000000000001")
USER_ID = UUID("20000000-0000-0000-0000-000000000001")
PASSWORD = "correct-current-password"


class _FakeAuthenticationService:
    """Stateful service double that keeps HTTP tests database-independent."""

    def __init__(self) -> None:
        self.principal = _principal()
        self.password = PASSWORD
        self.sequence = 0
        self.sessions: dict[str, AuthenticatedSession] = {}
        self.invalid_tokens: set[str] = set()
        self.rotated_hash_arguments: list[CsrfTokenHash] = []

    def authenticate(
        self,
        *,
        tenant_id: UUID,
        normalized_email: str,
        plaintext_password: str,
        now: datetime,
    ) -> AuthenticationFailure | AuthenticatedSession:
        del now
        if (
            tenant_id != TENANT_ID
            or normalized_email != self.principal.identity.normalized_email
            or plaintext_password != self.password
            or self.principal.status is not AccountStatus.ACTIVE
        ):
            return AuthenticationFailure()
        return self._issue(self.principal)

    def resolve_current_principal(
        self,
        *,
        raw_session_token: str,
        now: datetime,
    ) -> ResolvedPrincipal:
        del now
        authenticated = self.sessions.get(raw_session_token)
        if authenticated is None or raw_session_token in self.invalid_tokens:
            raise InvalidSessionError
        return ResolvedPrincipal(
            principal=authenticated.principal,
            session=authenticated.session,
        )

    def rotate_csrf_token(
        self,
        *,
        raw_session_token: str,
        now: datetime,
    ) -> RotatedCsrfToken:
        authenticated = self.sessions.get(raw_session_token)
        if (
            authenticated is None
            or raw_session_token in self.invalid_tokens
            or not authenticated.session.is_active(now)
        ):
            raise InvalidSessionError
        self.sequence += 1
        raw_csrf = f"raw-csrf-token-{self.sequence}"
        csrf_hash = hash_csrf_token(raw_csrf)
        self.rotated_hash_arguments.append(csrf_hash)
        updated_session = replace(
            authenticated.session,
            csrf_token_hash=csrf_hash,
        )
        self.sessions[raw_session_token] = replace(
            authenticated,
            csrf_token=raw_csrf,
            session=updated_session,
        )
        return RotatedCsrfToken(csrf_token=raw_csrf, session=updated_session)

    def logout(self, *, raw_session_token: str, now: datetime) -> None:
        del now
        self.invalid_tokens.add(raw_session_token)

    def change_password(
        self,
        *,
        raw_session_token: str,
        current_password: str,
        new_password: str,
        now: datetime,
    ) -> AuthenticationFailure | AuthenticatedSession:
        del now
        if current_password != self.password or raw_session_token in self.invalid_tokens:
            return AuthenticationFailure()
        self.password = new_password
        self.invalid_tokens.update(self.sessions)
        self.principal = replace(
            self.principal,
            identity=replace(
                self.principal.identity,
                authorization_version=self.principal.authorization_version + 1,
            ),
            must_change_password=False,
        )
        return self._issue(self.principal)

    def _issue(self, principal: Principal) -> AuthenticatedSession:
        self.sequence += 1
        raw_session = f"raw-session-token-{self.sequence}"
        raw_csrf = f"raw-csrf-token-{self.sequence}"
        now = datetime.now(UTC)
        session = SessionRecord(
            session_id=uuid4(),
            tenant_id=principal.tenant_id,
            user_id=principal.user_id,
            token_hash=hash_session_token(raw_session),
            csrf_token_hash=hash_csrf_token(raw_csrf),
            authorization_version=principal.authorization_version,
            created_at=now,
            expires_at=now + timedelta(hours=8),
            last_seen_at=now,
        )
        authenticated = AuthenticatedSession(
            session_token=raw_session,
            csrf_token=raw_csrf,
            principal=principal,
            session=session,
        )
        self.sessions[raw_session] = authenticated
        return authenticated


def _principal(
    *,
    status: AccountStatus = AccountStatus.ACTIVE,
    must_change_password: bool = False,
) -> Principal:
    return Principal(
        identity=UserIdentity(
            user_id=USER_ID,
            tenant_id=TENANT_ID,
            tenant_key="tenant-synthetic",
            department_id=None,
            normalized_email="employee@example.test",
            display_name="Synthetic Employee",
            status=status,
            authorization_version=1,
        ),
        role_keys=frozenset({RoleKey.EMPLOYEE}),
        permission_keys=frozenset({PermissionKey.PROFILE_READ_OWN, PermissionKey.HR_CHAT_USE}),
        must_change_password=must_change_password,
    )


def _application(
    service: _FakeAuthenticationService,
    *,
    settings: Settings | None = None,
) -> FastAPI:
    application = create_app(settings or Settings(app_env="test"))
    application.dependency_overrides[get_authentication_service] = lambda: service
    return application


def _login_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "tenant_id": str(TENANT_ID),
        "email": " Employee@Example.Test ",
        "password": PASSWORD,
    }
    payload.update(overrides)
    return payload


async def _login(client: AsyncClient, **overrides: object) -> Response:
    return await client.post(f"{AUTH_PATH}/login", json=_login_payload(**overrides))


def _csrf_header(login_response: Response) -> dict[str, str]:
    token = login_response.headers.get("X-CSRF-Token")
    assert token is not None
    return {"X-CSRF-Token": token}


@pytest.fixture
def auth_setup() -> tuple[Settings, _FakeAuthenticationService, FastAPI]:
    settings = Settings(app_env="test")
    service = _FakeAuthenticationService()
    return settings, service, _application(service, settings=settings)


async def test_login_sets_hardened_opaque_cookies_and_returns_safe_principal(
    auth_setup: tuple[Settings, _FakeAuthenticationService, FastAPI],
) -> None:
    settings, service, application = auth_setup
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        response = await _login(client)

    assert response.status_code == 200
    assert response.json() == {
        "user_id": str(USER_ID),
        "tenant_id": str(TENANT_ID),
        "tenant_key": "tenant-synthetic",
        "department_id": None,
        "normalized_email": "employee@example.test",
        "display_name": "Synthetic Employee",
        "account_status": "active",
        "roles": ["employee"],
        "permissions": ["hr_chat.use", "profile.read_own"],
        "must_change_password": False,
    }
    assert PASSWORD not in response.text
    assert "token_hash" not in response.text
    assert all(
        issued.session_token not in response.text and issued.csrf_token not in response.text
        for issued in service.sessions.values()
    )
    cookies = response.headers.get_list("set-cookie")
    session_cookie = next(
        value for value in cookies if value.startswith(settings.auth_session_cookie_name)
    )
    assert "HttpOnly" in session_cookie
    assert "Path=/" in session_cookie
    assert "SameSite=lax" in session_cookie
    assert f"Max-Age={settings.session_absolute_ttl_seconds}" in session_cookie
    assert "Domain=" not in session_cookie
    assert response.headers["X-CSRF-Token"]


async def test_secure_environment_uses_host_prefixed_secure_cookies() -> None:
    settings = Settings(
        app_env="production",
        cors_origins=["https://app.example.test"],
    )
    application = _application(_FakeAuthenticationService(), settings=settings)
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="https://testserver",
    ) as client:
        response = await _login(client)

    cookies = response.headers.get_list("set-cookie")
    assert any(value.startswith("__Host-oiap-session=") for value in cookies)
    assert any("Secure" in value for value in cookies)
    assert all("Domain=" not in value for value in cookies)


@pytest.mark.parametrize(
    "overrides",
    [
        {"password": "wrong-password"},
        {"email": "unknown@example.test"},
        {"tenant_id": str(uuid4())},
    ],
)
async def test_login_failures_are_generic(overrides: dict[str, object]) -> None:
    application = _application(_FakeAuthenticationService())
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        response = await _login(client, **overrides)

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Authentication failed."
    assert "unknown" not in response.text
    assert "password" not in response.text


@pytest.mark.parametrize(
    "status_value",
    [AccountStatus.PENDING, AccountStatus.REJECTED, AccountStatus.DISABLED],
)
async def test_inactive_accounts_receive_the_same_generic_failure(
    status_value: AccountStatus,
) -> None:
    service = _FakeAuthenticationService()
    service.principal = _principal(status=status_value)
    application = _application(service)
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        response = await _login(client)

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Authentication failed."


async def test_malformed_login_returns_common_422_contract() -> None:
    application = _application(_FakeAuthenticationService())
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        response = await client.post(
            f"{AUTH_PATH}/login",
            json={"tenant_id": "not-a-uuid", "email": "x", "password": ""},
        )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


async def test_me_is_server_resolved_and_ignores_spoofed_authorization_headers(
    auth_setup: tuple[Settings, _FakeAuthenticationService, FastAPI],
) -> None:
    _, _, application = auth_setup
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        assert (await _login(client)).status_code == 200
        response = await client.get(
            f"{AUTH_PATH}/me",
            headers={
                "X-User-ID": str(uuid4()),
                "X-Roles": "system_admin",
                "X-Permissions": "knowledge.document.approve",
            },
        )

    assert response.status_code == 200
    assert response.json()["roles"] == ["employee"]
    assert response.json()["permissions"] == ["hr_chat.use", "profile.read_own"]


async def test_me_allows_a_must_change_password_session() -> None:
    service = _FakeAuthenticationService()
    service.principal = _principal(must_change_password=True)
    application = _application(service)
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        await _login(client)
        response = await client.get(f"{AUTH_PATH}/me")

    assert response.status_code == 200
    assert response.json()["must_change_password"] is True


async def test_missing_invalid_and_stale_sessions_return_safe_401(
    auth_setup: tuple[Settings, _FakeAuthenticationService, FastAPI],
) -> None:
    settings, service, application = auth_setup
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        missing = await client.get(f"{AUTH_PATH}/me")
        client.cookies.set(settings.auth_session_cookie_name, "unknown-token")
        invalid = await client.get(f"{AUTH_PATH}/me")
        client.cookies.clear()
        await _login(client)
        live_token = client.cookies.get(settings.auth_session_cookie_name)
        assert live_token is not None
        service.invalid_tokens.add(live_token)
        stale = await client.get(f"{AUTH_PATH}/me")

    for response in (missing, invalid, stale):
        assert response.status_code == 401
        assert response.json()["error"]["message"] == "Authentication required."


@pytest.mark.parametrize("invalid_state", ["expired", "revoked", "stale"])
async def test_unusable_session_states_share_the_safe_401_contract(
    invalid_state: str,
) -> None:
    service = _FakeAuthenticationService()
    application = _application(service)
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        await _login(client)
        token = client.cookies.get("oiap-session")
        assert token is not None
        service.invalid_tokens.add(token)
        response = await client.get(
            f"{AUTH_PATH}/me",
            headers={"X-Test-Session-State": invalid_state},
        )

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Authentication required."


@pytest.mark.parametrize("csrf_mode", ["missing", "wrong_hash"])
async def test_logout_rejects_invalid_csrf(
    auth_setup: tuple[Settings, _FakeAuthenticationService, FastAPI],
    csrf_mode: str,
) -> None:
    settings, _, application = auth_setup
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        await _login(client)
        headers: dict[str, str] = {}
        if csrf_mode == "wrong_hash":
            headers["X-CSRF-Token"] = "wrong-token"
        response = await client.post(f"{AUTH_PATH}/logout", headers=headers)

    assert response.status_code == 403
    assert response.json()["error"]["message"] == "CSRF validation failed."


async def test_logout_revokes_session_clears_cookies_and_is_repeatable(
    auth_setup: tuple[Settings, _FakeAuthenticationService, FastAPI],
) -> None:
    settings, service, application = auth_setup
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        login_response = await _login(client)
        token = client.cookies.get(settings.auth_session_cookie_name)
        assert token is not None
        response = await client.post(
            f"{AUTH_PATH}/logout",
            headers=_csrf_header(login_response),
        )
        repeated = await client.post(f"{AUTH_PATH}/logout")
        me_response = await client.get(f"{AUTH_PATH}/me")

    assert response.status_code == 204
    assert repeated.status_code == 204
    assert token in service.invalid_tokens
    assert me_response.status_code == 401
    assert all("Max-Age=0" in value for value in response.headers.get_list("set-cookie"))


async def test_logout_allows_the_configured_development_origin(
    auth_setup: tuple[Settings, _FakeAuthenticationService, FastAPI],
) -> None:
    _, _, application = auth_setup
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        login_response = await _login(client)
        response = await client.post(
            f"{AUTH_PATH}/logout",
            headers={
                **_csrf_header(login_response),
                "Origin": "http://localhost:3000",
            },
        )

    assert response.status_code == 204


async def test_logout_rejects_an_untrusted_browser_origin(
    auth_setup: tuple[Settings, _FakeAuthenticationService, FastAPI],
) -> None:
    _, _, application = auth_setup
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        login_response = await _login(client)
        response = await client.post(
            f"{AUTH_PATH}/logout",
            headers={
                **_csrf_header(login_response),
                "Origin": "https://untrusted.example.test",
            },
        )

    assert response.status_code == 403
    assert response.json()["error"]["message"] == "CSRF validation failed."


async def test_logout_allows_a_configured_production_https_origin() -> None:
    settings = Settings(
        app_env="production",
        cors_origins=["https://app.example.test"],
    )
    application = _application(_FakeAuthenticationService(), settings=settings)
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="https://testserver",
    ) as client:
        login_response = await _login(client)
        response = await client.post(
            f"{AUTH_PATH}/logout",
            headers={
                **_csrf_header(login_response),
                "Origin": "https://app.example.test",
            },
        )

    assert response.status_code == 204


async def test_change_password_requires_csrf_and_rotates_the_session(
    auth_setup: tuple[Settings, _FakeAuthenticationService, FastAPI],
) -> None:
    settings, service, application = auth_setup
    service.principal = _principal(must_change_password=True)
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        login_response = await _login(client)
        old_token = client.cookies.get(settings.auth_session_cookie_name)
        missing_csrf = await client.post(
            f"{AUTH_PATH}/change-password",
            json={"current_password": PASSWORD, "new_password": "new-password"},
        )
        changed = await client.post(
            f"{AUTH_PATH}/change-password",
            json={"current_password": PASSWORD, "new_password": "new-password"},
            headers=_csrf_header(login_response),
        )
        new_token = client.cookies.get(settings.auth_session_cookie_name)
        me_response = await client.get(f"{AUTH_PATH}/me")

    assert missing_csrf.status_code == 403
    assert changed.status_code == 200
    assert changed.json()["must_change_password"] is False
    assert old_token != new_token
    assert changed.headers["X-CSRF-Token"] != login_response.headers["X-CSRF-Token"]
    assert old_token in service.invalid_tokens
    assert me_response.status_code == 200


async def test_wrong_current_password_returns_generic_401_without_rotation(
    auth_setup: tuple[Settings, _FakeAuthenticationService, FastAPI],
) -> None:
    settings, _, application = auth_setup
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        login_response = await _login(client)
        old_token = client.cookies.get(settings.auth_session_cookie_name)
        response = await client.post(
            f"{AUTH_PATH}/change-password",
            json={
                "current_password": "wrong-current-password",
                "new_password": "new-password",
            },
            headers=_csrf_header(login_response),
        )

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Authentication failed."
    assert client.cookies.get(settings.auth_session_cookie_name) == old_token


async def test_csrf_validation_uses_constant_time_comparisons(
    auth_setup: tuple[Settings, _FakeAuthenticationService, FastAPI],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import vora_oiap.api.dependencies as dependencies

    settings, _, application = auth_setup
    original_compare = dependencies.secrets.compare_digest
    comparisons: list[tuple[object, object]] = []

    def tracked_compare(left: object, right: object) -> bool:
        comparisons.append((left, right))
        return original_compare(left, right)  # type: ignore[arg-type]

    monkeypatch.setattr(dependencies.secrets, "compare_digest", tracked_compare)
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        login_response = await _login(client)
        response = await client.post(
            f"{AUTH_PATH}/logout",
            headers=_csrf_header(login_response),
        )

    assert response.status_code == 204
    assert len(comparisons) == 1


async def test_csrf_bootstrap_rotates_token_without_a_previous_csrf_header(
    auth_setup: tuple[Settings, _FakeAuthenticationService, FastAPI],
) -> None:
    _, service, application = auth_setup
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        login_response = await _login(client)
        old_csrf = login_response.headers["X-CSRF-Token"]
        response = await client.post(
            f"{AUTH_PATH}/csrf",
            headers={"Origin": "http://localhost:3000"},
        )

    new_csrf = response.headers["X-CSRF-Token"]
    assert response.status_code == 204
    assert response.content == b""
    assert response.headers["Cache-Control"] == "no-store"
    assert new_csrf != old_csrf
    assert service.rotated_hash_arguments == [hash_csrf_token(new_csrf)]


async def test_csrf_bootstrap_requires_a_valid_session() -> None:
    application = _application(_FakeAuthenticationService())
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        response = await client.post(
            f"{AUTH_PATH}/csrf",
            headers={"Origin": "http://localhost:3000"},
        )

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Authentication required."


@pytest.mark.parametrize("invalid_state", ["invalid", "revoked", "expired", "stale"])
async def test_csrf_bootstrap_rejects_unusable_sessions(invalid_state: str) -> None:
    settings = Settings(app_env="test")
    service = _FakeAuthenticationService()
    application = _application(service, settings=settings)
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        await _login(client)
        raw_session = client.cookies.get(settings.auth_session_cookie_name)
        assert raw_session is not None
        service.invalid_tokens.add(raw_session)
        response = await client.post(
            f"{AUTH_PATH}/csrf",
            headers={
                "Origin": "http://localhost:3000",
                "X-Test-Session-State": invalid_state,
            },
        )

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Authentication required."


async def test_csrf_bootstrap_rejects_an_unexpected_origin(
    auth_setup: tuple[Settings, _FakeAuthenticationService, FastAPI],
) -> None:
    _, _, application = auth_setup
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        await _login(client)
        response = await client.post(
            f"{AUTH_PATH}/csrf",
            headers={"Origin": "https://unexpected.example.test"},
        )

    assert response.status_code == 403
    assert response.json()["error"]["message"] == "CSRF validation failed."


async def test_csrf_bootstrap_accepts_configured_production_https_origin() -> None:
    settings = Settings(
        app_env="production",
        cors_origins=["https://app.example.test"],
    )
    application = _application(_FakeAuthenticationService(), settings=settings)
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="https://testserver",
    ) as client:
        await _login(client)
        response = await client.post(
            f"{AUTH_PATH}/csrf",
            headers={"Origin": "https://app.example.test"},
        )

    assert response.status_code == 204
    assert response.headers["X-CSRF-Token"]


async def test_rotated_csrf_rejects_old_token_and_accepts_new_token(
    auth_setup: tuple[Settings, _FakeAuthenticationService, FastAPI],
) -> None:
    _, _, application = auth_setup
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        login_response = await _login(client)
        old_csrf = login_response.headers["X-CSRF-Token"]
        bootstrap = await client.post(
            f"{AUTH_PATH}/csrf",
            headers={"Origin": "http://localhost:3000"},
        )
        new_csrf = bootstrap.headers["X-CSRF-Token"]
        old_attempt = await client.post(
            f"{AUTH_PATH}/logout",
            headers={
                "Origin": "http://localhost:3000",
                "X-CSRF-Token": old_csrf,
            },
        )
        new_attempt = await client.post(
            f"{AUTH_PATH}/logout",
            headers={
                "Origin": "http://localhost:3000",
                "X-CSRF-Token": new_csrf,
            },
        )

    assert old_attempt.status_code == 403
    assert new_attempt.status_code == 204


PRODUCTION_ORIGINS = [
    "https://d2d2u4ttuwfwlz.cloudfront.net",
    "https://oiap.vora-technologies.com",
]


@pytest.mark.parametrize("origin", PRODUCTION_ORIGINS)
async def test_production_transition_cors_csrf_and_secure_session(
    origin: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Match ECS environment loading, not just explicit Settings constructor values.
    monkeypatch.setenv("CORS_ORIGINS", json.dumps(PRODUCTION_ORIGINS))
    settings = Settings(app_env="production")
    assert settings.auth_trusted_origins == frozenset(PRODUCTION_ORIGINS)
    application = _application(_FakeAuthenticationService(), settings=settings)
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url=origin,
        headers={"Origin": origin},
    ) as client:
        preflight = await client.options(
            f"{AUTH_PATH}/login",
            headers={
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type,x-csrf-token",
            },
        )
        login = await _login(client)
        me = await client.get(f"{AUTH_PATH}/me")
        bootstrap = await client.post(f"{AUTH_PATH}/csrf")
        missing = await client.post(f"{AUTH_PATH}/logout")
        wrong = await client.post(f"{AUTH_PATH}/logout", headers={"X-CSRF-Token": "wrong"})
        logout = await client.post(f"{AUTH_PATH}/logout", headers=_csrf_header(bootstrap))
    assert preflight.status_code == 200
    assert login.status_code == me.status_code == 200
    assert bootstrap.status_code == logout.status_code == 204
    assert missing.status_code == wrong.status_code == 403
    for response in (preflight, login, bootstrap):
        assert response.headers["access-control-allow-origin"] == origin
        assert response.headers["access-control-allow-credentials"] == "true"
    assert "X-CSRF-Token" in bootstrap.headers["access-control-expose-headers"]
    cookie = login.headers["set-cookie"]
    assert cookie.startswith("__Host-oiap-session=")
    assert all(flag in cookie for flag in ("Secure", "HttpOnly", "SameSite=lax", "Path=/"))
    assert "Domain=" not in cookie


@pytest.mark.parametrize("origin", ["https://untrusted.example.test", "null", None])
async def test_production_transition_rejects_untrusted_or_missing_origin(
    origin: str | None,
) -> None:
    settings = Settings(app_env="production", cors_origins=PRODUCTION_ORIGINS)
    application = _application(_FakeAuthenticationService(), settings=settings)
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url=PRODUCTION_ORIGINS[1],
    ) as client:
        login = await _login(client)
        headers = {"Origin": origin} if origin is not None else {}
        bootstrap = await client.post(f"{AUTH_PATH}/csrf", headers=headers)
        logout = await client.post(
            f"{AUTH_PATH}/logout",
            headers={**headers, **_csrf_header(login)},
        )
        if origin is not None:
            preflight = await client.options(
                f"{AUTH_PATH}/login",
                headers={**headers, "Access-Control-Request-Method": "POST"},
            )
            assert preflight.status_code == 400
            assert "access-control-allow-origin" not in preflight.headers
    assert bootstrap.status_code == logout.status_code == 403
    assert "access-control-allow-origin" not in bootstrap.headers


async def test_failed_credentials_are_committed_before_the_401(
    auth_setup: tuple[Settings, _FakeAuthenticationService, FastAPI],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, service, application = auth_setup
    session = Mock(spec=Session)
    application.dependency_overrides[get_session] = lambda: session
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        failed_login = await _login(client, password="wrong-password")
        assert failed_login.status_code == 401
        assert session.commit.call_count == 1

        login_response = await _login(client)
        change_password = service.change_password

        def change_password_after_reset(**kwargs: Any) -> Any:
            session.commit.reset_mock()
            return change_password(**kwargs)

        monkeypatch.setattr(service, "change_password", change_password_after_reset)
        failed_change = await client.post(
            f"{AUTH_PATH}/change-password",
            json={"current_password": "wrong-password", "new_password": "new-password"},
            headers=_csrf_header(login_response),
        )
    assert failed_change.status_code == 401
    session.commit.assert_called_once_with()


async def test_session_activity_is_committed_only_for_a_valid_session(
    auth_setup: tuple[Settings, _FakeAuthenticationService, FastAPI],
) -> None:
    _, service, application = auth_setup
    session = Mock(spec=Session)
    application.dependency_overrides[get_session] = lambda: session
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        await _login(client)
        session.commit.reset_mock()
        assert (await client.get(f"{AUTH_PATH}/me")).status_code == 200
        session.commit.assert_called_once_with()

        session.commit.reset_mock()
        service.invalid_tokens.update(service.sessions)
        assert (await client.get(f"{AUTH_PATH}/me")).status_code == 401
        session.commit.assert_not_called()


async def test_login_interrupted_by_an_account_change_is_not_committed(
    auth_setup: tuple[Settings, _FakeAuthenticationService, FastAPI],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, service, application = auth_setup
    session = Mock(spec=Session)
    application.dependency_overrides[get_session] = lambda: session
    monkeypatch.setattr(service, "authenticate", Mock(side_effect=InvalidSessionError))
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        response = await _login(client)
    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Authentication failed."
    assert "set-cookie" not in response.headers
    session.commit.assert_not_called()


async def test_password_change_interrupted_by_the_service_is_not_committed(
    auth_setup: tuple[Settings, _FakeAuthenticationService, FastAPI],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, service, application = auth_setup
    session = Mock(spec=Session)
    application.dependency_overrides[get_session] = lambda: session

    def interrupt_change(**_: Any) -> None:
        # The session activity is saved before the operation starts.
        session.commit.assert_called_once_with()
        session.commit.reset_mock()
        raise InvalidSessionError

    monkeypatch.setattr(service, "change_password", interrupt_change)
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        login_response = await _login(client)
        response = await client.post(
            f"{AUTH_PATH}/change-password",
            json={"current_password": PASSWORD, "new_password": "new-password"},
            headers=_csrf_header(login_response),
        )
    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Authentication failed."
    session.commit.assert_not_called()


async def test_login_has_its_own_request_limit_per_client(
    auth_setup: tuple[Settings, _FakeAuthenticationService, FastAPI],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _, application = auth_setup
    # A fixed clock keeps every request in one window.
    monkeypatch.setattr(
        "vora_oiap.core.rate_limit.time",
        SimpleNamespace(time=lambda: 1_800_000_000.0),
    )
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    ) as client:
        for _ in range(settings.login_rate_limit_requests):
            assert (await _login(client, password="wrong-password")).status_code == 401
        limited = await _login(client)
        other_client = await client.post(
            f"{AUTH_PATH}/login",
            json=_login_payload(),
            headers={"X-Forwarded-For": "203.0.113.99, 198.51.100.5"},
        )
        hr_question = await client.post("/api/v1/hr/ask", json={})

    assert limited.status_code == 429
    assert limited.headers["Retry-After"] == "60"
    assert limited.json()["error"]["message"] == "Too many requests. Please retry shortly."
    assert other_client.status_code == 200
    assert hr_question.status_code != 429
