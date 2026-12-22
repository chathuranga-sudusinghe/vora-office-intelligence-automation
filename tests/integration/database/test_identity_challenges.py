"""PostgreSQL integration tests for identity OTP challenge lifecycle."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from vora_oiap.domain.identity_challenges import (
    OtpChallengePurpose,
    OtpVerificationStatus,
    PlaintextOtp,
)
from vora_oiap.repositories.postgres.identity import PostgresIdentityRepository
from vora_oiap.repositories.postgres.identity_challenges import (
    PostgresIdentityChallengeRepository,
)
from vora_oiap.services.identity_challenges import (
    KeyedOtpHasher,
    OtpChallengePolicy,
    OtpChallengeService,
)

SYNTHETIC_TENANT_ID = UUID("8a2a1bd7-c66e-5aae-8ef3-616e351ffd75")
KEY = b"integration-test-otp-key-material-32-bytes"


def _create_user(session: Session, *, tenant_id: UUID = SYNTHETIC_TENANT_ID) -> UUID:
    repository = PostgresIdentityRepository(session)
    email = f"otp-{uuid4()}@example.test"
    return repository.create_pending_user(
        tenant_id=tenant_id,
        department_id=None,
        email=email,
        normalized_email=email,
        display_name="OTP Test User",
        created_by_user_id=None,
        created_by_actor_ref="system:integration-test",
        correlation_id=f"otp-user-{uuid4()}",
    ).user_id


def _service(session: Session, *, now: datetime) -> OtpChallengeService:
    return OtpChallengeService(
        repository=PostgresIdentityChallengeRepository(session),
        hasher=KeyedOtpHasher(KEY),
        policy=OtpChallengePolicy(lifetime=timedelta(minutes=10), max_attempts=3),
        clock=lambda: now,
    )


def test_migration_upgrade_and_downgrade(
    postgres_engine: Engine,
    database_settings_environment: None,
) -> None:
    configuration = Config("alembic.ini")
    try:
        command.downgrade(configuration, "base")
        command.upgrade(configuration, "0003_identity_otp_challenges")
        columns = {
            column["name"]
            for column in inspect(postgres_engine).get_columns("identity_otp_challenges")
        }
        assert "otp_hash" in columns
        assert "plaintext_otp" not in columns
        command.downgrade(configuration, "0002_identity_rbac_foundation")
        assert "identity_otp_challenges" not in inspect(postgres_engine).get_table_names()
    finally:
        command.downgrade(configuration, "base")


def test_persistence_supersession_scope_and_lifecycle(migrated_engine: Engine) -> None:
    now = datetime.now(UTC)
    with Session(migrated_engine, expire_on_commit=False) as session:
        user_id = _create_user(session)
        service = _service(session, now=now)
        first = service.create_challenge(
            tenant_id=SYNTHETIC_TENANT_ID,
            user_id=user_id,
            purpose=OtpChallengePurpose.ACCOUNT_ACTIVATION,
            correlation_id="first",
        )
        replacement = service.create_challenge(
            tenant_id=SYNTHETIC_TENANT_ID,
            user_id=user_id,
            purpose=OtpChallengePurpose.ACCOUNT_ACTIVATION,
            correlation_id="replacement",
        )
        recovery = service.create_challenge(
            tenant_id=SYNTHETIC_TENANT_ID,
            user_id=user_id,
            purpose=OtpChallengePurpose.PASSWORD_RECOVERY,
            correlation_id="recovery",
        )

        assert (
            service.verify_challenge(
                challenge_id=first.challenge.challenge_id,
                tenant_id=SYNTHETIC_TENANT_ID,
                user_id=user_id,
                purpose=OtpChallengePurpose.ACCOUNT_ACTIVATION,
                plaintext_otp=first.plaintext_otp,
            ).status
            is OtpVerificationStatus.SUPERSEDED
        )
        assert (
            service.verify_challenge(
                challenge_id=replacement.challenge.challenge_id,
                tenant_id=uuid4(),
                user_id=user_id,
                purpose=OtpChallengePurpose.ACCOUNT_ACTIVATION,
                plaintext_otp=replacement.plaintext_otp,
            ).status
            is OtpVerificationStatus.NOT_FOUND
        )
        assert (
            service.verify_challenge(
                challenge_id=replacement.challenge.challenge_id,
                tenant_id=SYNTHETIC_TENANT_ID,
                user_id=uuid4(),
                purpose=OtpChallengePurpose.ACCOUNT_ACTIVATION,
                plaintext_otp=replacement.plaintext_otp,
            ).status
            is OtpVerificationStatus.NOT_FOUND
        )
        assert (
            service.verify_challenge(
                challenge_id=replacement.challenge.challenge_id,
                tenant_id=SYNTHETIC_TENANT_ID,
                user_id=user_id,
                purpose=OtpChallengePurpose.PASSWORD_RECOVERY,
                plaintext_otp=replacement.plaintext_otp,
            ).status
            is OtpVerificationStatus.NOT_FOUND
        )

        wrong = service.verify_challenge(
            challenge_id=replacement.challenge.challenge_id,
            tenant_id=SYNTHETIC_TENANT_ID,
            user_id=user_id,
            purpose=OtpChallengePurpose.ACCOUNT_ACTIVATION,
            plaintext_otp=PlaintextOtp(
                "000000" if replacement.plaintext_otp.value != "000000" else "999999"
            ),
        )
        assert wrong.status is OtpVerificationStatus.INVALID
        assert wrong.failed_attempt_count == 1
        verified = service.verify_challenge(
            challenge_id=replacement.challenge.challenge_id,
            tenant_id=SYNTHETIC_TENANT_ID,
            user_id=user_id,
            purpose=OtpChallengePurpose.ACCOUNT_ACTIVATION,
            plaintext_otp=replacement.plaintext_otp,
        )
        assert verified.status is OtpVerificationStatus.VERIFIED
        assert (
            service.verify_challenge(
                challenge_id=replacement.challenge.challenge_id,
                tenant_id=SYNTHETIC_TENANT_ID,
                user_id=user_id,
                purpose=OtpChallengePurpose.ACCOUNT_ACTIVATION,
                plaintext_otp=replacement.plaintext_otp,
            ).status
            is OtpVerificationStatus.CONSUMED
        )
        assert recovery.challenge.superseded_at is None


def test_expiry_max_attempts_and_transaction_rollback(migrated_engine: Engine) -> None:
    now = datetime.now(UTC)
    with Session(migrated_engine, expire_on_commit=False) as session:
        user_id = _create_user(session)
        service = _service(session, now=now)
        created = service.create_challenge(
            tenant_id=SYNTHETIC_TENANT_ID,
            user_id=user_id,
            purpose=OtpChallengePurpose.PASSWORD_RECOVERY,
            correlation_id="expiry",
        )
        session.commit()
        expired_service = _service(session, now=now + timedelta(minutes=11))
        assert (
            expired_service.verify_challenge(
                challenge_id=created.challenge.challenge_id,
                tenant_id=SYNTHETIC_TENANT_ID,
                user_id=user_id,
                purpose=OtpChallengePurpose.PASSWORD_RECOVERY,
                plaintext_otp=created.plaintext_otp,
            ).status
            is OtpVerificationStatus.EXPIRED
        )

        current = service.create_challenge(
            tenant_id=SYNTHETIC_TENANT_ID,
            user_id=user_id,
            purpose=OtpChallengePurpose.PASSWORD_RECOVERY,
            correlation_id="attempts",
        )
        wrong = PlaintextOtp("000000" if current.plaintext_otp.value != "000000" else "999999")
        statuses = [
            service.verify_challenge(
                challenge_id=current.challenge.challenge_id,
                tenant_id=SYNTHETIC_TENANT_ID,
                user_id=user_id,
                purpose=OtpChallengePurpose.PASSWORD_RECOVERY,
                plaintext_otp=wrong,
            ).status
            for _ in range(3)
        ]
        assert statuses == [
            OtpVerificationStatus.INVALID,
            OtpVerificationStatus.INVALID,
            OtpVerificationStatus.MAX_ATTEMPTS_EXCEEDED,
        ]
        assert (
            service.verify_challenge(
                challenge_id=current.challenge.challenge_id,
                tenant_id=SYNTHETIC_TENANT_ID,
                user_id=user_id,
                purpose=OtpChallengePurpose.PASSWORD_RECOVERY,
                plaintext_otp=current.plaintext_otp,
            ).status
            is OtpVerificationStatus.MAX_ATTEMPTS_EXCEEDED
        )

        rolled_back_id = service.create_challenge(
            tenant_id=SYNTHETIC_TENANT_ID,
            user_id=user_id,
            purpose=OtpChallengePurpose.ACCOUNT_ACTIVATION,
            correlation_id="rollback",
        ).challenge.challenge_id
        session.rollback()
    with migrated_engine.connect() as connection:
        assert (
            connection.scalar(
                text("SELECT count(*) FROM identity_otp_challenges WHERE id = :id"),
                {"id": rolled_back_id},
            )
            == 0
        )


def test_foreign_key_and_purpose_constraints(migrated_engine: Engine) -> None:
    now = datetime.now(UTC)
    with Session(migrated_engine) as session:
        user_id = _create_user(session)
        session.commit()

    with pytest.raises(IntegrityError):
        with migrated_engine.begin() as connection:
            connection.execute(
                text("""
                INSERT INTO identity_otp_challenges
                    (id, tenant_id, user_id, purpose, otp_hash, correlation_id, expires_at)
                VALUES (
                    :id, :tenant_id, :user_id, :purpose,
                    :otp_hash, :correlation_id, :expires_at
                )
            """),
                {
                    "id": uuid4(),
                    "tenant_id": SYNTHETIC_TENANT_ID,
                    "user_id": user_id,
                    "purpose": "unsupported",
                    "otp_hash": b"x" * 32,
                    "correlation_id": "purpose-constraint",
                    "expires_at": now + timedelta(minutes=5),
                },
            )

    with pytest.raises(IntegrityError):
        with migrated_engine.begin() as connection:
            connection.execute(
                text("""
                INSERT INTO identity_otp_challenges
                    (id, tenant_id, user_id, purpose, otp_hash, correlation_id, expires_at)
                VALUES (
                    :id, :tenant_id, :user_id, :purpose,
                    :otp_hash, :correlation_id, :expires_at
                )
            """),
                {
                    "id": uuid4(),
                    "tenant_id": SYNTHETIC_TENANT_ID,
                    "user_id": uuid4(),
                    "purpose": OtpChallengePurpose.ACCOUNT_ACTIVATION.value,
                    "otp_hash": b"x" * 32,
                    "correlation_id": "foreign-key-constraint",
                    "expires_at": now + timedelta(minutes=5),
                },
            )


def test_concurrent_verification_consumes_only_once(migrated_engine: Engine) -> None:
    now = datetime.now(UTC)
    with Session(migrated_engine, expire_on_commit=False) as setup:
        user_id = _create_user(setup)
        created = _service(setup, now=now).create_challenge(
            tenant_id=SYNTHETIC_TENANT_ID,
            user_id=user_id,
            purpose=OtpChallengePurpose.ACCOUNT_ACTIVATION,
            correlation_id="concurrent",
        )
        setup.commit()

    barrier = Barrier(2)

    def verify() -> OtpVerificationStatus:
        with Session(migrated_engine) as session:
            barrier.wait()
            result = _service(session, now=now).verify_challenge(
                challenge_id=created.challenge.challenge_id,
                tenant_id=SYNTHETIC_TENANT_ID,
                user_id=user_id,
                purpose=OtpChallengePurpose.ACCOUNT_ACTIVATION,
                plaintext_otp=created.plaintext_otp,
            )
            session.commit()
            return result.status

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = [
            future.result() for future in (executor.submit(verify), executor.submit(verify))
        ]
    assert sorted(statuses) == sorted(
        [OtpVerificationStatus.VERIFIED, OtpVerificationStatus.CONSUMED]
    )
