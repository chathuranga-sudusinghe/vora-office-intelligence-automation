"""Sign-in flow through the real routes, service, repositories and PostgreSQL."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from threading import Barrier

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from vora_oiap.api.dependencies import get_authentication_components
from vora_oiap.core.config import Settings
from vora_oiap.core.database import create_session_factory
from vora_oiap.main import create_app
from vora_oiap.repositories.postgres.identity import PostgresIdentityRepository
from vora_oiap.repositories.postgres.sessions import PostgresSessionRepository
from vora_oiap.services.dev_identity_bootstrap import (
    SYNTHETIC_TENANT_ID,
    SYNTHETIC_USER_EMAIL,
    SYNTHETIC_USER_ID,
    bootstrap_dev_identity,
)
from vora_oiap.services.passwords import Argon2idPasswordHasher, PasswordVerification
from vora_oiap.services.tokens import (
    IssuedOpaqueTokens,
    SecureOpaqueTokenIssuer,
    hash_csrf_token,
    hash_session_token,
)

AUTH_PATH = "/api/v1/auth"
PASSWORD = "synthetic-sign-in-password"
WRONG_PASSWORD = "synthetic-wrong-password"
THRESHOLD = 5


@pytest.fixture()
def application(migrated_engine: Engine) -> Iterator[FastAPI]:
    # The request limit is tested without a database, so it stays out of the way here.
    settings = Settings(
        app_env="test",
        failed_login_threshold=THRESHOLD,
        login_rate_limit_requests=1000,
        session_last_seen_update_interval_seconds=300,
    )
    with Session(migrated_engine) as session, session.begin():
        bootstrap_dev_identity(
            session=session,
            settings=settings,
            explicit_app_env="test",
            plaintext_password=PASSWORD,
        )
    app = create_app(settings)
    # A limit on lock waits makes a test fail instead of hanging.
    engine = create_engine(
        migrated_engine.url,
        connect_args={"options": "-c lock_timeout=10s"},
        hide_parameters=True,
    )
    app.state.session_factory = create_session_factory(engine)
    yield app
    engine.dispose()


def _client(application: FastAPI) -> AsyncClient:
    return AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
    )


async def _login(client: AsyncClient, password: str) -> Response:
    return await client.post(
        f"{AUTH_PATH}/login",
        json={
            "tenant_id": str(SYNTHETIC_TENANT_ID),
            "email": SYNTHETIC_USER_EMAIL,
            "password": password,
        },
    )


async def _lock_account(application: FastAPI) -> None:
    async with _client(application) as attacker:
        for _ in range(THRESHOLD):
            assert (await _login(attacker, WRONG_PASSWORD)).status_code == 401


def _credential_state(engine: Engine) -> tuple[int, datetime | None]:
    with Session(engine) as session:
        row = session.execute(
            text(
                "SELECT failed_login_count, locked_until FROM user_credentials "
                "WHERE user_id = :user_id"
            ),
            {"user_id": SYNTHETIC_USER_ID},
        ).one()
    return row.failed_login_count, row.locked_until


def _authorization_version(engine: Engine) -> int:
    with Session(engine) as session:
        version: int = session.execute(
            text("SELECT authorization_version FROM users WHERE id = :user_id"),
            {"user_id": SYNTHETIC_USER_ID},
        ).scalar_one()
    return version


def _end_lock(engine: Engine) -> None:
    with Session(engine) as session, session.begin():
        session.execute(
            text("UPDATE user_credentials SET locked_until = :ended WHERE user_id = :user_id"),
            {"ended": datetime.now(UTC) - timedelta(seconds=1), "user_id": SYNTHETIC_USER_ID},
        )


def _set_tenant_status(application: FastAPI, status: str) -> None:
    with application.state.session_factory.begin() as session:
        session.execute(
            text("UPDATE tenants SET status = :status WHERE id = :tenant_id"),
            {"status": status, "tenant_id": SYNTHETIC_TENANT_ID},
        )


def _session_counts(engine: Engine) -> tuple[int, int]:
    """Return the number of live and revoked sessions of the synthetic user."""
    with Session(engine) as session:
        row = session.execute(
            text(
                "SELECT count(*) FILTER (WHERE revoked_at IS NULL) AS live, "
                "count(*) FILTER (WHERE revoked_at IS NOT NULL) AS revoked "
                "FROM auth_sessions WHERE user_id = :user_id"
            ),
            {"user_id": SYNTHETIC_USER_ID},
        ).one()
    return row.live, row.revoked


async def _change_password(client: AsyncClient, login: Response, new_password: str) -> Response:
    return await client.post(
        f"{AUTH_PATH}/change-password",
        json={"current_password": PASSWORD, "new_password": new_password},
        headers={"X-CSRF-Token": login.headers["X-CSRF-Token"]},
    )


async def test_wrong_passwords_lock_the_account(
    application: FastAPI,
    migrated_engine: Engine,
) -> None:
    await _lock_account(application)

    count, locked_until = _credential_state(migrated_engine)
    assert count == THRESHOLD
    assert locked_until is not None
    async with _client(application) as client:
        response = await _login(client, PASSWORD)
    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Authentication failed."


async def test_one_wrong_password_after_a_lock_does_not_lock_again(
    application: FastAPI,
    migrated_engine: Engine,
) -> None:
    await _lock_account(application)
    _end_lock(migrated_engine)

    async with _client(application) as client:
        assert (await _login(client, WRONG_PASSWORD)).status_code == 401
        assert _credential_state(migrated_engine) == (1, None)
        assert (await _login(client, PASSWORD)).status_code == 200
    assert _credential_state(migrated_engine) == (0, None)


async def test_lock_keeps_a_session_that_can_log_out_but_not_change_the_password(
    application: FastAPI,
    migrated_engine: Engine,
) -> None:
    async with _client(application) as client:
        login = await _login(client, PASSWORD)
        assert login.status_code == 200
        csrf = {"X-CSRF-Token": login.headers["X-CSRF-Token"]}
        cookies = dict(client.cookies)
        await _lock_account(application)

        assert (await client.get(f"{AUTH_PATH}/me")).status_code == 200
        changed = await client.post(
            f"{AUTH_PATH}/change-password",
            json={"current_password": PASSWORD, "new_password": "synthetic-new-password"},
            headers=csrf,
        )
        assert changed.status_code == 401
        assert (await client.post(f"{AUTH_PATH}/logout", headers=csrf)).status_code == 204

    _end_lock(migrated_engine)
    async with AsyncClient(
        transport=ASGITransport(app=application),
        base_url="http://testserver",
        cookies=cookies,
    ) as replay:
        assert (await replay.get(f"{AUTH_PATH}/me")).status_code == 401


async def test_wrong_current_password_is_counted(
    application: FastAPI,
    migrated_engine: Engine,
) -> None:
    async with _client(application) as client:
        login = await _login(client, PASSWORD)
        response = await client.post(
            f"{AUTH_PATH}/change-password",
            json={"current_password": WRONG_PASSWORD, "new_password": "synthetic-new-password"},
            headers={"X-CSRF-Token": login.headers["X-CSRF-Token"]},
        )

    assert response.status_code == 401
    assert _credential_state(migrated_engine) == (1, None)


def _run_during_verification(
    monkeypatch: pytest.MonkeyPatch,
    action: Callable[[], object],
) -> None:
    """Run ``action`` after a correct password is verified and before any write.

    An action that uses the database takes its session from the application, so that the limit on
    lock waits applies to it too.
    """

    class InterleavingPasswordHasher(Argon2idPasswordHasher):
        def verify_password(
            self,
            *,
            password_hash: str,
            plaintext_password: str,
        ) -> PasswordVerification:
            result = super().verify_password(
                password_hash=password_hash,
                plaintext_password=plaintext_password,
            )
            if result.is_valid:
                action()
            return result

    components = replace(
        get_authentication_components(),
        password_hasher=InterleavingPasswordHasher(),
    )
    monkeypatch.setattr(
        "vora_oiap.api.dependencies.get_authentication_components",
        lambda: components,
    )


@pytest.mark.parametrize("operation", ["login", "change_password"])
async def test_lock_set_during_verification_is_kept(
    application: FastAPI,
    migrated_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
) -> None:
    lock_until = datetime.now(UTC) + timedelta(minutes=15)

    def lock_account() -> None:
        with application.state.session_factory.begin() as session:
            PostgresIdentityRepository(session).record_failed_login(
                tenant_id=SYNTHETIC_TENANT_ID,
                user_id=SYNTHETIC_USER_ID,
                attempted_at=datetime.now(UTC),
                lockout_threshold=1,
                lockout_until=lock_until,
            )

    async with _client(application) as client:
        login = await _login(client, PASSWORD)
        assert login.status_code == 200
        _run_during_verification(monkeypatch, lock_account)
        if operation == "login":
            response = await _login(client, PASSWORD)
        else:
            response = await _change_password(client, login, "synthetic-new-password")

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Authentication failed."
    assert _credential_state(migrated_engine) == (1, lock_until)
    assert _session_counts(migrated_engine) == (1, 0)


async def test_logout_during_a_password_change_cancels_the_change(
    application: FastAPI,
    migrated_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _client(application) as client:
        login = await _login(client, PASSWORD)
        assert login.status_code == 200
        (raw_session_token,) = client.cookies.values()
        async with _client(application) as other:
            for _ in range(2):
                assert (await _login(other, WRONG_PASSWORD)).status_code == 401
        assert _credential_state(migrated_engine) == (2, None)
        authorization_version = _authorization_version(migrated_engine)

        def log_out() -> None:
            with application.state.session_factory.begin() as session:
                sessions = PostgresSessionRepository(session)
                record = sessions.get_session_by_token_hash(
                    token_hash=hash_session_token(raw_session_token)
                )
                assert record is not None
                sessions.revoke_session(
                    tenant_id=record.tenant_id,
                    session_id=record.session_id,
                    revoked_at=datetime.now(UTC),
                    reason="logout",
                )

        with monkeypatch.context() as patch:
            _run_during_verification(patch, log_out)
            response = await _change_password(client, login, "synthetic-new-password")
        assert response.status_code == 401
        assert response.json()["error"]["message"] == "Authentication failed."
        assert _session_counts(migrated_engine) == (0, 1)
        assert _credential_state(migrated_engine) == (2, None)
        assert _authorization_version(migrated_engine) == authorization_version

        assert (await _login(client, "synthetic-new-password")).status_code == 401
        assert (await _login(client, PASSWORD)).status_code == 200


async def test_session_created_during_a_password_change_is_revoked(
    application: FastAPI,
    migrated_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def create_other_session() -> None:
        # The new session is created after the password change took its time.
        with application.state.session_factory.begin() as session:
            user = PostgresIdentityRepository(session).get_user_by_id(
                tenant_id=SYNTHETIC_TENANT_ID,
                user_id=SYNTHETIC_USER_ID,
            )
            assert user is not None
            PostgresSessionRepository(session).create_session(
                tenant_id=SYNTHETIC_TENANT_ID,
                user_id=SYNTHETIC_USER_ID,
                token_hash=hash_session_token("synthetic-other-session"),
                csrf_token_hash=hash_csrf_token("synthetic-other-csrf"),
                authorization_version=user.authorization_version,
                expires_at=datetime.now(UTC) + timedelta(hours=1),
            )

    async with _client(application) as client:
        login = await _login(client, PASSWORD)
        assert login.status_code == 200
        with monkeypatch.context() as patch:
            _run_during_verification(patch, create_other_session)
            response = await _change_password(client, login, "synthetic-new-password")
        assert response.status_code == 200
        assert _session_counts(migrated_engine) == (1, 2)
        assert (await client.get(f"{AUTH_PATH}/me")).status_code == 200

    async with _client(application) as client:
        assert (await _login(client, PASSWORD)).status_code == 401
        assert (await _login(client, "synthetic-new-password")).status_code == 200


async def test_overlapping_password_changes_from_two_sessions_keep_one_password(
    application: FastAPI,
    migrated_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    new_passwords = ("synthetic-first-password", "synthetic-second-password")
    async with _client(application) as first, _client(application) as second:
        logins = [await _login(client, PASSWORD) for client in (first, second)]
        assert [login.status_code for login in logins] == [200, 200]
        # Old activity makes each request update its own session row first.
        with Session(migrated_engine) as session, session.begin():
            session.execute(
                text(
                    "UPDATE auth_sessions SET created_at = created_at - interval '1 hour', "
                    "last_seen_at = last_seen_at - interval '1 hour' WHERE user_id = :user_id"
                ),
                {"user_id": SYNTHETIC_USER_ID},
            )

        # Both requests verify the same current password before either one writes.
        both_verified = Barrier(2, timeout=30)
        with monkeypatch.context() as patch:
            _run_during_verification(patch, both_verified.wait)
            # Both requests finish before the patch is removed, also when one of them fails.
            results = await asyncio.gather(
                *(
                    _change_password(client, login, new_password)
                    for client, login, new_password in zip(
                        (first, second), logins, new_passwords, strict=True
                    )
                ),
                return_exceptions=True,
            )
        statuses = []
        for result in results:
            if isinstance(result, BaseException):
                raise result
            statuses.append(result.status_code)
        assert sorted(statuses) == [200, 401]
        with Session(migrated_engine) as session:
            activity_updates = session.scalar(
                text(
                    "SELECT count(*) FROM auth_sessions WHERE user_id = :user_id "
                    "AND revoked_at IS NOT NULL "
                    "AND last_seen_at > created_at + interval '30 minutes'"
                ),
                {"user_id": SYNTHETIC_USER_ID},
            )
        assert activity_updates == 2

        me = [(await client.get(f"{AUTH_PATH}/me")).status_code for client in (first, second)]
        assert me == statuses

    async with _client(application) as client:
        sign_ins = [(await _login(client, password)).status_code for password in new_passwords]
        assert sign_ins == statuses
        assert (await _login(client, PASSWORD)).status_code == 401


async def test_disabled_tenant_blocks_sign_in_and_existing_sessions(
    application: FastAPI,
    migrated_engine: Engine,
) -> None:
    async with _client(application) as client, _client(application) as other:
        login = await _login(client, PASSWORD)
        assert login.status_code == 200
        assert (await client.get(f"{AUTH_PATH}/me")).status_code == 200

        _set_tenant_status(application, "disabled")

        assert (await client.get(f"{AUTH_PATH}/me")).status_code == 401
        changed = await _change_password(client, login, "synthetic-new-password")
        assert changed.status_code == 401
        for password in (PASSWORD, WRONG_PASSWORD):
            response = await _login(other, password)
            assert response.status_code == 401
            assert response.json()["error"]["message"] == "Authentication failed."
        assert _credential_state(migrated_engine) == (0, None)
        assert _session_counts(migrated_engine) == (1, 0)

        _set_tenant_status(application, "active")
        assert (await _login(other, PASSWORD)).status_code == 200


@pytest.mark.parametrize("operation", ["login", "change_password"])
async def test_tenant_disabled_during_verification_saves_nothing(
    application: FastAPI,
    migrated_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
) -> None:
    async with _client(application) as client, _client(application) as other:
        login = await _login(client, PASSWORD)
        assert login.status_code == 200
        assert (await _login(other, WRONG_PASSWORD)).status_code == 401
        authorization_version = _authorization_version(migrated_engine)

        with monkeypatch.context() as patch:
            _run_during_verification(patch, lambda: _set_tenant_status(application, "disabled"))
            if operation == "login":
                response = await _login(other, PASSWORD)
            else:
                response = await _change_password(client, login, "synthetic-new-password")
        assert response.status_code == 401
        assert response.json()["error"]["message"] == "Authentication failed."
        assert _credential_state(migrated_engine) == (1, None)
        assert _session_counts(migrated_engine) == (1, 0)
        assert _authorization_version(migrated_engine) == authorization_version

        _set_tenant_status(application, "active")
        assert (await _login(other, "synthetic-new-password")).status_code == 401
        assert (await _login(other, PASSWORD)).status_code == 200


@pytest.mark.parametrize(
    ("operation", "session_counts"),
    [("login", (2, 0)), ("change_password", (1, 1))],
)
async def test_session_created_while_the_tenant_is_disabled_is_rejected(
    application: FastAPI,
    migrated_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
    session_counts: tuple[int, int],
) -> None:
    class DisablingTokenIssuer(SecureOpaqueTokenIssuer):
        """Disable the tenant after the final check and before the session is created."""

        def issue_tokens(self) -> IssuedOpaqueTokens:
            _set_tenant_status(application, "disabled")
            return super().issue_tokens()

    async with _client(application) as client, _client(application) as other:
        login = await _login(client, PASSWORD)
        assert login.status_code == 200

        components = replace(get_authentication_components(), token_issuer=DisablingTokenIssuer())
        with monkeypatch.context() as patch:
            patch.setattr(
                "vora_oiap.api.dependencies.get_authentication_components",
                lambda: components,
            )
            if operation == "login":
                caller, response = other, await _login(other, PASSWORD)
            else:
                caller = client
                response = await _change_password(client, login, "synthetic-new-password")
        assert response.status_code == 200
        assert _session_counts(migrated_engine) == session_counts

        # The next request carries the new session, not a missing or revoked one.
        (raw_session_token,) = caller.cookies.values()
        with Session(migrated_engine) as session:
            record = PostgresSessionRepository(session).get_session_by_token_hash(
                token_hash=hash_session_token(raw_session_token)
            )
        assert record is not None
        assert record.revoked_at is None
        assert (await caller.get(f"{AUTH_PATH}/me")).status_code == 401
