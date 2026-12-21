"""Provider-independent invitation approval and account activation orchestration."""

from __future__ import annotations

import hashlib
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID, uuid4

from vora_oiap.domain.authorization import AccessContext, evaluate_permission
from vora_oiap.domain.identity import (
    AccountStatus,
    PermissionKey,
    Principal,
    RoleKey,
    UserApprovalDecisionType,
)
from vora_oiap.domain.identity_challenges import (
    OtpChallengePurpose,
    OtpVerificationStatus,
    PlaintextOtp,
)
from vora_oiap.domain.invitations import (
    ActivatedAccount,
    ActivationContinuationStatus,
    ActivationContinuationTokenHash,
    ActivationDeliveryPayload,
    ApprovedInvitation,
    InvitationResult,
    IssuedActivationContinuation,
)
from vora_oiap.repositories.identity import IdentityRepository
from vora_oiap.repositories.identity_challenges import IdentityChallengeRepository
from vora_oiap.repositories.invitations import InvitationActivationRepository
from vora_oiap.services.identity_challenges import OtpChallengeService
from vora_oiap.services.passwords import PasswordHasher

ACTIVATION_PATH = "/activate"
CONTINUATION_ENTROPY_BYTES = 32


class InvitationActivationError(ValueError):
    """Safe failure for unauthorized or invalid invitation activation state."""


class PasswordPolicy(Protocol):
    """Replaceable first-password policy boundary."""

    def validate(self, plaintext_password: str) -> None: ...


@dataclass(frozen=True, slots=True)
class BoundedPasswordPolicy:
    """Baseline input bounds without claiming an unapproved complexity policy."""

    min_length: int = 1
    max_length: int = 1024

    def validate(self, plaintext_password: str) -> None:
        if not self.min_length <= len(plaintext_password) <= self.max_length:
            raise InvitationActivationError("Password does not satisfy policy")


@dataclass(frozen=True, slots=True)
class InvitationActivationPolicy:
    continuation_lifetime: timedelta = timedelta(minutes=10)

    def __post_init__(self) -> None:
        if self.continuation_lifetime <= timedelta(0):
            raise ValueError("continuation_lifetime must be positive")


def hash_activation_continuation(raw_token: str) -> ActivationContinuationTokenHash:
    """Hash one high-entropy opaque continuation for server-side lookup."""
    return ActivationContinuationTokenHash(
        hashlib.sha256(raw_token.encode("utf-8")).digest()
    )


class InvitationActivationService:
    """Coordinate invitation and activation in caller-owned transactions."""

    def __init__(
        self,
        *,
        identities: IdentityRepository,
        challenge_repository: IdentityChallengeRepository,
        challenges: OtpChallengeService,
        activations: InvitationActivationRepository,
        password_hasher: PasswordHasher,
        password_policy: PasswordPolicy,
        policy: InvitationActivationPolicy | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._identities = identities
        self._challenge_repository = challenge_repository
        self._challenges = challenges
        self._activations = activations
        self._password_hasher = password_hasher
        self._password_policy = password_policy
        self._policy = policy or InvitationActivationPolicy()
        self._clock = clock or (lambda: datetime.now(UTC))

    def invite_user(
        self,
        *,
        actor: Principal,
        department_id: UUID | None,
        email: str,
        display_name: str,
        correlation_id: str,
    ) -> InvitationResult:
        self._require_permission(actor, PermissionKey.USER_CREATE)
        normalized_email = email.strip().lower()
        if not normalized_email:
            raise InvitationActivationError("Invitation email must not be blank")
        identity = self._identities.create_pending_user(
            tenant_id=actor.tenant_id,
            department_id=department_id,
            email=email.strip(),
            normalized_email=normalized_email,
            display_name=display_name.strip(),
            created_by_user_id=actor.user_id,
            created_by_actor_ref=f"user:{actor.user_id}",
            correlation_id=correlation_id,
        )
        self._activations.record_audit(
            actor_ref=f"user:{actor.user_id}",
            action="invitation.requested",
            target_user_id=identity.user_id,
            correlation_id=correlation_id,
            outcome="succeeded",
        )
        return InvitationResult(identity)

    def approve_and_issue_activation(
        self,
        *,
        actor: Principal,
        target_user_id: UUID,
        requester_user_id: UUID,
        approved_role_keys: tuple[RoleKey, ...],
        reason: str,
        correlation_id: str,
    ) -> ApprovedInvitation:
        self._require_permission(actor, PermissionKey.USER_APPROVE)
        if approved_role_keys:
            self._require_permission(actor, PermissionKey.ROLE_ASSIGN)
        if actor.user_id in {requester_user_id, target_user_id}:
            raise InvitationActivationError("Invitation requires a separate approver")
        approval = self._identities.decide_pending_user(
            tenant_id=actor.tenant_id,
            target_user_id=target_user_id,
            requester_user_id=requester_user_id,
            approver_user_id=actor.user_id,
            approver_actor_ref=f"user:{actor.user_id}",
            decision=UserApprovalDecisionType.APPROVED,
            reason=reason,
            correlation_id=correlation_id,
            approved_role_keys=approved_role_keys,
        )
        if approval.identity.status is not AccountStatus.PENDING:
            raise InvitationActivationError("Approved invitation is not pending activation")
        created = self._challenges.create_challenge(
            tenant_id=actor.tenant_id,
            user_id=target_user_id,
            purpose=OtpChallengePurpose.ACCOUNT_ACTIVATION,
            correlation_id=correlation_id,
        )
        self._activations.record_audit(
            actor_ref=f"user:{actor.user_id}",
            action="invitation.approved",
            target_user_id=target_user_id,
            correlation_id=correlation_id,
            outcome="succeeded",
        )
        return ApprovedInvitation(
            approval=approval,
            delivery=ActivationDeliveryPayload(
                tenant_key=approval.identity.tenant_key,
                registered_email=approval.identity.normalized_email,
                activation_path=ACTIVATION_PATH,
                expires_at=created.challenge.expires_at,
                challenge=created,
            ),
        )

    def verify_activation_otp(
        self,
        *,
        tenant_key: str,
        registered_email: str,
        plaintext_otp: PlaintextOtp,
        correlation_id: str,
    ) -> IssuedActivationContinuation:
        tenant = self._activations.resolve_active_tenant(tenant_key=tenant_key)
        if tenant is None:
            raise InvitationActivationError("Activation verification failed")
        user = self._identities.get_user_by_normalized_email(
            tenant_id=tenant.tenant_id,
            normalized_email=registered_email.strip().lower(),
        )
        if (
            user is None
            or user.status is not AccountStatus.PENDING
            or not self._activations.is_user_approved(
                tenant_id=tenant.tenant_id, user_id=user.user_id
            )
        ):
            raise InvitationActivationError("Activation verification failed")
        challenge = self._challenge_repository.get_current_challenge(
            tenant_id=tenant.tenant_id,
            user_id=user.user_id,
            purpose=OtpChallengePurpose.ACCOUNT_ACTIVATION,
        )
        if challenge is None:
            raise InvitationActivationError("Activation verification failed")
        verification = self._challenges.verify_challenge(
            challenge_id=challenge.challenge_id,
            tenant_id=tenant.tenant_id,
            user_id=user.user_id,
            purpose=OtpChallengePurpose.ACCOUNT_ACTIVATION,
            plaintext_otp=plaintext_otp,
        )
        if verification.status is not OtpVerificationStatus.VERIFIED:
            self._activations.record_audit(
                actor_ref="activation-request",
                action="activation.otp_verified",
                target_user_id=user.user_id,
                correlation_id=correlation_id,
                outcome=verification.status.value,
            )
            raise InvitationActivationError("Activation verification failed")

        now = self._clock()
        raw_token = secrets.token_urlsafe(CONTINUATION_ENTROPY_BYTES)
        continuation = self._activations.create_continuation(
            continuation_id=uuid4(),
            tenant_id=tenant.tenant_id,
            user_id=user.user_id,
            challenge_id=challenge.challenge_id,
            token_hash=hash_activation_continuation(raw_token),
            correlation_id=correlation_id,
            created_at=now,
            expires_at=now + self._policy.continuation_lifetime,
        )
        self._activations.record_audit(
            actor_ref="activation-request",
            action="activation.otp_verified",
            target_user_id=user.user_id,
            correlation_id=correlation_id,
            outcome="succeeded",
        )
        return IssuedActivationContinuation(raw_token, continuation)

    def complete_first_password(
        self,
        *,
        tenant_key: str,
        registered_email: str,
        raw_continuation_token: str,
        plaintext_password: str,
        correlation_id: str,
    ) -> ActivatedAccount:
        tenant = self._activations.resolve_active_tenant(tenant_key=tenant_key)
        if tenant is None:
            raise InvitationActivationError("Account activation failed")
        user = self._identities.get_user_by_normalized_email(
            tenant_id=tenant.tenant_id,
            normalized_email=registered_email.strip().lower(),
        )
        if user is None:
            raise InvitationActivationError("Account activation failed")
        self._password_policy.validate(plaintext_password)
        password_hash = self._password_hasher.hash_password(plaintext_password)
        result = self._activations.complete_activation(
            token_hash=hash_activation_continuation(raw_continuation_token),
            tenant_id=tenant.tenant_id,
            user_id=user.user_id,
            password_hash=password_hash,
            completed_at=self._clock(),
            correlation_id=correlation_id,
        )
        if result.status is not ActivationContinuationStatus.VALID or result.identity is None:
            raise InvitationActivationError("Account activation failed")
        return ActivatedAccount(result.identity)

    @staticmethod
    def _require_permission(actor: Principal, permission: PermissionKey) -> None:
        decision = evaluate_permission(AccessContext.from_principal(actor), permission)
        if not decision.allowed:
            raise InvitationActivationError("Invitation operation is not authorized")
