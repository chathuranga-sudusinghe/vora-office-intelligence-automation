"""Sign-in flow through the real routes, service, repositories and PostgreSQL."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from vora_oiap.core.config import Settings
from vora_oiap.core.database import create_session_factory
from vora_oiap.main import create_app
from vora_oiap.services.dev_identity_bootstrap import (
    SYNTHETIC_TENANT_ID,
    SYNTHETIC_USER_EMAIL,
    SYNTHETIC_USER_ID,
    bootstrap_dev_identity,
)

AUTH_PATH = "/api/v1/auth"
PASSWORD = "synthetic-sign-in-password"
WRONG_PASSWORD = "synthetic-wrong-password"
THRESHOLD = 5


@pytest.fixture()
def application(migrated_engine: Engine) -> FastAPI:
    # The request limit is tested without a database, so it stays out of the way here.
    settings = Settings(
        app_env="test",
        failed_login_threshold=THRESHOLD,
        login_rate_limit_requests=1000,
    )
    with Session(migrated_engine) as session, session.begin():
        bootstrap_dev_identity(
            session=session,
            settings=settings,
            explicit_app_env="test",
            plaintext_password=PASSWORD,
        )
    app = create_app(settings)
    app.state.session_factory = create_session_factory(migrated_engine)
    return app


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


def _end_lock(engine: Engine) -> None:
    with Session(engine) as session, session.begin():
        session.execute(
            text("UPDATE user_credentials SET locked_until = :ended WHERE user_id = :user_id"),
            {"ended": datetime.now(UTC) - timedelta(seconds=1), "user_id": SYNTHETIC_USER_ID},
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
