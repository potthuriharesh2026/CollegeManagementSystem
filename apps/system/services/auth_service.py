from __future__ import annotations

import secrets
from datetime import timedelta
from uuid import UUID

import pyotp
from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone

from apps.core.errors import (
    ConflictError,
    ForbiddenError,
    RateLimitError,
    UnauthorizedError,
    ValidationDomainError,
)
from apps.core.ratelimit import (
    check_and_increment_rate_limit,
    clear_rate_limit,
    get_rate_limit_count,
)
from apps.system.audit import record_audit
from apps.system.auth import (
    AuthActor,
    hash_secret,
    issue_session_tokens,
    load_user_roles_and_permissions,
    rotate_user_session,
)
from apps.system.models import (
    Institution,
    PasswordResetToken,
    User,
    UserMfaSecret,
    UserSession,
)
from apps.system.schemas import (
    AuthMeOut,
    LoginIn,
    MfaDisableIn,
    MfaSetupOut,
    MfaVerifyIn,
    MfaVerifyOut,
    PasswordChangeIn,
    PasswordResetConfirmIn,
    PasswordResetRequestOut,
    SessionOut,
    TokenPairOut,
)

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15


def _validate_new_password(raw_password: str, user: User | None = None) -> None:
    try:
        validate_password(raw_password, user=user)
    except DjangoValidationError as exc:
        raise ValidationDomainError("; ".join(exc.messages)) from exc


def _verify_mfa_credential(user: User, totp_code: str, recovery_code: str) -> bool:
    mfa = UserMfaSecret.objects.filter(user=user, verified_at__isnull=False).first()
    if mfa is None:
        return False
    if totp_code:
        totp = pyotp.TOTP(mfa.totp_secret)
        if totp.verify(totp_code.strip(), valid_window=1):
            return True
    if recovery_code:
        code_hash = hash_secret(recovery_code.strip().upper())
        hashes = list(mfa.recovery_code_hashes or [])
        if code_hash in hashes:
            hashes.remove(code_hash)
            mfa.recovery_code_hashes = hashes
            mfa.save(update_fields=["recovery_code_hashes", "updated_at"])
            return True
    return False


def login_user(payload: LoginIn, *, ip_address: str = "", user_agent: str = "") -> TokenPairOut:
    """Authenticate user with email/password, rate limits, lockout checks, and optional MFA."""
    email = payload.email.strip().lower()
    ip_key = ip_address or "direct"
    ip_max = int(getattr(settings, "LOGIN_IP_MAX_FAILURES", 10))
    email_max = int(getattr(settings, "LOGIN_EMAIL_MAX_FAILURES", 8))
    if (
        get_rate_limit_count("login_fail_ip", ip_key, window_seconds=60) >= ip_max
        or get_rate_limit_count("login_fail_email", email, window_seconds=60) >= email_max
    ):
        raise RateLimitError("Too many failed login attempts; please try again shortly")

    user = User.objects.select_related("institution").filter(email=email).first()
    if user is None or not user.is_active or user.deleted_at is not None:
        check_and_increment_rate_limit(
            "login_fail_ip", ip_key, limit=ip_max, window_seconds=60
        )
        check_and_increment_rate_limit(
            "login_fail_email", email, limit=email_max, window_seconds=60
        )
        raise UnauthorizedError("Invalid email or password")

    if user.institution is not None and user.institution.status != Institution.Status.ACTIVE:
        raise ForbiddenError("Institution is suspended")

    now = timezone.now()
    if user.locked_until is not None and user.locked_until > now:
        raise ForbiddenError("Account temporarily locked due to repeated failed login attempts")

    if not user.check_password(payload.password):
        attempts = user.failed_login_attempts + 1
        locked_until = (
            now + timedelta(minutes=LOCKOUT_MINUTES)
            if attempts >= MAX_FAILED_ATTEMPTS
            else None
        )
        User.objects.filter(id=user.id).update(
            failed_login_attempts=attempts,
            locked_until=locked_until,
        )
        check_and_increment_rate_limit(
            "login_fail_ip", ip_key, limit=ip_max, window_seconds=60
        )
        check_and_increment_rate_limit(
            "login_fail_email", email, limit=email_max, window_seconds=60
        )
        raise UnauthorizedError("Invalid email or password")

    auth_method = "pwd"
    if user.mfa_enabled:
        if not payload.totp_code and not payload.recovery_code:
            raise UnauthorizedError("MFA code required")
        if not _verify_mfa_credential(user, payload.totp_code, payload.recovery_code):
            check_and_increment_rate_limit(
                "login_fail_ip", ip_key, limit=ip_max, window_seconds=60
            )
            check_and_increment_rate_limit(
                "login_fail_email", email, limit=email_max, window_seconds=60
            )
            raise UnauthorizedError("Invalid MFA code")
        auth_method = "mfa"

    clear_rate_limit("login_fail_email", email)
    User.objects.filter(id=user.id).update(
        failed_login_attempts=0,
        locked_until=None,
        last_login=now,
    )
    pair, session = issue_session_tokens(
        user,
        ip_address=ip_address,
        user_agent=user_agent,
        method=auth_method,
    )
    if user.institution_id is not None:
        from apps.core.rls import tenant_atomic

        with tenant_atomic(user.institution_id):
            record_audit(
                institution_id=user.institution_id,
                action="auth.login",
                resource_type="User",
                resource_id=user.id,
                actor_user_id=user.id,
                actor_email=user.email,
                ip_address=ip_address,
                metadata={"method": auth_method, "session_id": str(session.id)},
            )
    return TokenPairOut(
        access_token=pair.access_token,
        refresh_token=pair.refresh_token,
        expires_in=int(getattr(settings, "JWT_ACCESS_EXPIRES_SECONDS", 900)),
        session_id=session.id,
    )


def refresh_tokens(
    refresh_claims: dict, *, ip_address: str = "", user_agent: str = ""
) -> TokenPairOut:
    """Rotate refresh token pair using validated refresh claims."""
    pair = rotate_user_session(refresh_claims, ip_address=ip_address, user_agent=user_agent)
    sid_raw = pair.access_claims.get("sid")
    return TokenPairOut(
        access_token=pair.access_token,
        refresh_token=pair.refresh_token,
        expires_in=int(getattr(settings, "JWT_ACCESS_EXPIRES_SECONDS", 900)),
        session_id=UUID(str(sid_raw)) if sid_raw else None,
    )


def logout_session(actor: AuthActor) -> dict[str, str]:
    """Revoke the current session."""
    if actor.session_id is not None:
        UserSession.objects.filter(id=actor.session_id, revoked_at__isnull=True).update(
            revoked_at=timezone.now(),
            revoked_reason="user_logout",
        )
    return {"status": "logged_out"}


def logout_all_sessions(actor: AuthActor) -> dict[str, str]:
    """Revoke all active sessions and bump user token_version."""
    if actor.user_id is None:
        raise UnauthorizedError("No user bound to token")
    with transaction.atomic():
        user = User.objects.select_for_update().get(id=actor.user_id)
        user.token_version += 1
        user.save(update_fields=["token_version", "updated_at"])
        UserSession.objects.filter(user_id=user.id, revoked_at__isnull=True).update(
            revoked_at=timezone.now(),
            revoked_reason="logout_all",
        )
    return {"status": "all_sessions_revoked"}


def get_auth_me(actor: AuthActor) -> AuthMeOut:
    """Return current authenticated caller profile and live permissions."""
    if actor.auth_type == "api_key":
        return AuthMeOut(
            user_id=actor.user_id,
            email=actor.email,
            full_name=actor.email,
            institution_id=actor.institution_id,
            is_platform_admin=False,
            mfa_enabled=False,
            roles=[],
            permissions=sorted(actor.permissions),
            auth_type="api_key",
        )
    user = User.objects.filter(id=actor.user_id).first()
    if user is None:
        raise UnauthorizedError("User not found")
    role_codes, perm_codes = load_user_roles_and_permissions(user)
    return AuthMeOut(
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        institution_id=user.institution_id,
        is_platform_admin=user.is_platform_admin,
        mfa_enabled=user.mfa_enabled,
        roles=role_codes,
        permissions=perm_codes,
        auth_type="jwt",
    )


def change_password(actor: AuthActor, payload: PasswordChangeIn) -> dict[str, str]:
    """Change current user's password and revoke existing sessions."""
    if actor.user_id is None or actor.auth_type != "jwt":
        raise ForbiddenError("Password change requires user JWT authentication")
    user = User.objects.get(id=actor.user_id)
    if not user.check_password(payload.old_password):
        raise UnauthorizedError("Current password is incorrect")
    _validate_new_password(payload.new_password, user=user)

    with transaction.atomic():
        user.set_password(payload.new_password)
        user.password_changed_at = timezone.now()
        user.token_version += 1
        user.save(update_fields=["password", "password_changed_at", "token_version", "updated_at"])
        UserSession.objects.filter(user_id=user.id, revoked_at__isnull=True).update(
            revoked_at=timezone.now(),
            revoked_reason="password_changed",
        )
    return {"status": "password_changed"}


def request_password_reset(email: str, *, ip_address: str = "") -> PasswordResetRequestOut:
    """Create a short-lived hashed password reset token (delivery queued via outbox/comm)."""
    norm_email = email.strip().lower()
    if not check_and_increment_rate_limit(
        "pwd_reset_ip", ip_address or "direct", limit=20, window_seconds=300
    ) or not check_and_increment_rate_limit(
        "pwd_reset_email", norm_email, limit=5, window_seconds=300
    ):
        raise RateLimitError("Too many password reset requests; please try again later")

    user = User.objects.filter(
        email=norm_email, is_active=True, deleted_at__isnull=True
    ).first()
    if user is None:
        return PasswordResetRequestOut(status="accepted")

    raw_token = secrets.token_urlsafe(32)
    PasswordResetToken.objects.create(
        user=user,
        token_hash=hash_secret(raw_token),
        expires_at=timezone.now() + timedelta(minutes=30),
    )
    return PasswordResetRequestOut(
        status="accepted",
        reset_token_preview=raw_token if settings.DEBUG else "",
    )


def confirm_password_reset(payload: PasswordResetConfirmIn) -> dict[str, str]:
    """Verify password reset token, update password, and revoke active sessions."""
    token_hash = hash_secret(payload.token.strip())
    with transaction.atomic():
        record = (
            PasswordResetToken.objects.select_for_update()
            .select_related("user")
            .filter(token_hash=token_hash, used_at__isnull=True)
            .first()
        )
        if record is None or record.expires_at <= timezone.now():
            raise ValidationDomainError("Invalid or expired password reset token")
        user = record.user
        _validate_new_password(payload.new_password, user=user)
        user.set_password(payload.new_password)
        user.password_changed_at = timezone.now()
        user.token_version += 1
        user.save(update_fields=["password", "password_changed_at", "token_version", "updated_at"])
        record.used_at = timezone.now()
        record.save(update_fields=["used_at", "updated_at"])
        UserSession.objects.filter(user_id=user.id, revoked_at__isnull=True).update(
            revoked_at=timezone.now(),
            revoked_reason="password_reset",
        )
    return {"status": "password_reset"}


def setup_mfa(actor: AuthActor) -> MfaSetupOut:
    """Generate TOTP secret and provisioning URI for the authenticated user."""
    if actor.user_id is None or actor.auth_type != "jwt":
        raise ForbiddenError("MFA setup requires user JWT authentication")
    user = User.objects.get(id=actor.user_id)
    if user.mfa_enabled:
        raise ConflictError("MFA is already enabled for this account")
    secret = pyotp.random_base32()
    UserMfaSecret.objects.update_or_create(
        user=user,
        defaults={
            "totp_secret": secret,
            "verified_at": None,
            "recovery_code_hashes": [],
        },
    )
    issuer = getattr(settings, "MFA_ISSUER_NAME", "CollegeManagementSystem")
    uri = pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name=issuer)
    return MfaSetupOut(secret=secret, provisioning_uri=uri)


def verify_and_enable_mfa(actor: AuthActor, payload: MfaVerifyIn) -> MfaVerifyOut:
    """Verify initial TOTP code, enable MFA, and return one-time recovery codes."""
    if actor.user_id is None or actor.auth_type != "jwt":
        raise ForbiddenError("MFA verification requires user JWT authentication")
    user = User.objects.get(id=actor.user_id)
    mfa = UserMfaSecret.objects.filter(user=user).first()
    if mfa is None:
        raise ValidationDomainError("MFA setup has not been initiated")
    totp = pyotp.TOTP(mfa.totp_secret)
    if not totp.verify(payload.totp_code.strip(), valid_window=1):
        raise UnauthorizedError("Invalid TOTP verification code")

    recovery_codes = [secrets.token_hex(4).upper() for _ in range(8)]
    mfa.verified_at = timezone.now()
    mfa.recovery_code_hashes = [hash_secret(code) for code in recovery_codes]
    mfa.save(update_fields=["verified_at", "recovery_code_hashes", "updated_at"])

    user.mfa_enabled = True
    user.save(update_fields=["mfa_enabled", "updated_at"])
    return MfaVerifyOut(mfa_enabled=True, recovery_codes=recovery_codes)


def disable_mfa(actor: AuthActor, payload: MfaDisableIn) -> dict[str, bool]:
    """Disable MFA after verifying password and current TOTP or recovery code."""
    if actor.user_id is None or actor.auth_type != "jwt":
        raise ForbiddenError("MFA disable requires user JWT authentication")
    user = User.objects.get(id=actor.user_id)
    if user.mfa_enforced:
        raise ForbiddenError("MFA is enforced by your institution policy")
    if not user.check_password(payload.password):
        raise UnauthorizedError("Current password is incorrect")
    if not _verify_mfa_credential(user, payload.totp_code, payload.recovery_code):
        raise UnauthorizedError("Valid TOTP or recovery code is required to disable MFA")

    UserMfaSecret.objects.filter(user=user).delete()
    user.mfa_enabled = False
    user.save(update_fields=["mfa_enabled", "updated_at"])
    return {"mfa_enabled": False}


def list_sessions(actor: AuthActor) -> list[SessionOut]:
    if actor.user_id is None:
        raise ForbiddenError("Session listing requires user authentication")
    return [
        SessionOut(
            id=s.id,
            ip_address=s.ip_address or "",
            user_agent=s.user_agent,
            expires_at=s.expires_at,
            revoked_at=s.revoked_at,
            created_at=s.created_at,
        )
        for s in UserSession.objects.filter(user_id=actor.user_id).order_by("-created_at")
    ]


def revoke_session(actor: AuthActor, session_id: UUID) -> dict[str, str]:
    if actor.user_id is None:
        raise ForbiddenError("Session revocation requires user authentication")
    updated = UserSession.objects.filter(
        id=session_id, user_id=actor.user_id, revoked_at__isnull=True
    ).update(revoked_at=timezone.now(), revoked_reason="user_revoked")
    if not updated:
        raise ConflictError("Active session not found")
    return {"status": "revoked"}
