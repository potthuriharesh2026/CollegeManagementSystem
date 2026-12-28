from __future__ import annotations

from typing import Any

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.db.models import Q

from apps.core.models import TenantScopedModel, TimestampedUUIDModel


class Institution(TimestampedUUIDModel):
    """Tenant root representing a college/university institution."""

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        SUSPENDED = "SUSPENDED", "Suspended"

    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=64, unique=True)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.ACTIVE, db_index=True
    )
    timezone = models.CharField(max_length=64, default="Asia/Kolkata")
    dpdp_dpo_email = models.EmailField(blank=True, default="")
    data_retention_days = models.PositiveIntegerField(default=2555)
    settings_json = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "system_institution"
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class UserManager(BaseUserManager["User"]):
    """Manager for custom tenant-scoped User model with email login."""

    use_in_migrations = True

    def create_user(
        self,
        email: str,
        password: str | None = None,
        *,
        full_name: str = "",
        institution: Institution | None = None,
        institution_id: Any = None,
        is_platform_admin: bool = False,
        **extra_fields: Any,
    ) -> User:
        if not email:
            raise ValueError("Email address is required")
        if not is_platform_admin and institution is None and institution_id is None:
            raise ValueError("Non-platform users must belong to an institution")

        normalized_email = self.normalize_email(email).lower()
        user = self.model(
            email=normalized_email,
            full_name=full_name,
            institution=institution,
            institution_id=institution_id if institution is None else institution.id,
            is_platform_admin=is_platform_admin,
            **extra_fields,
        )
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(
        self,
        email: str,
        password: str,
        *,
        full_name: str = "Platform Superadmin",
        **extra_fields: Any,
    ) -> User:
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        return self.create_user(
            email=email,
            password=password,
            full_name=full_name,
            is_platform_admin=True,
            **extra_fields,
        )


class User(AbstractBaseUser, PermissionsMixin, TimestampedUUIDModel):
    """Custom system User model using UUID PK and email authentication."""

    institution = models.ForeignKey(
        Institution,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="users",
        db_index=True,
    )
    email = models.EmailField(unique=True, max_length=254)
    full_name = models.CharField(max_length=255)
    phone = models.CharField(max_length=32, blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)
    is_staff = models.BooleanField(default=False)
    is_platform_admin = models.BooleanField(default=False)
    mfa_enabled = models.BooleanField(default=False)
    mfa_enforced = models.BooleanField(default=False)
    token_version = models.PositiveIntegerField(default=0)
    failed_login_attempts = models.PositiveIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    password_changed_at = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        db_table = "system_user"
        constraints = [
            models.CheckConstraint(
                condition=Q(institution__isnull=False) | Q(is_platform_admin=True),
                name="chk_user_institution_or_platform_admin",
            )
        ]
        indexes = [
            models.Index(fields=["institution", "is_active"], name="idx_user_inst_active"),
        ]

    @property
    def username(self) -> str:
        """Compatibility property expected by django-bolt JWT token helpers."""
        return self.email

    def __str__(self) -> str:
        return self.email


class UserSession(TimestampedUUIDModel):
    """Tracks refresh token families and session revocation state."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sessions")
    institution = models.ForeignKey(
        Institution, on_delete=models.PROTECT, null=True, blank=True, related_name="sessions"
    )
    token_family_id = models.UUIDField(db_index=True)
    refresh_jti = models.UUIDField(db_index=True)
    token_version = models.PositiveIntegerField(default=0)
    ip_address = models.CharField(max_length=64, blank=True, default="")
    user_agent = models.CharField(max_length=255, blank=True, default="")
    expires_at = models.DateTimeField(db_index=True)
    last_refreshed_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True, db_index=True)
    revoked_reason = models.CharField(max_length=64, blank=True, default="")

    class Meta:
        db_table = "system_user_session"
        indexes = [
            models.Index(fields=["user", "revoked_at"], name="idx_session_user_revoked"),
        ]


class UserMfaSecret(TimestampedUUIDModel):
    """Stores TOTP secret and hashed one-time recovery codes for a user."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="mfa_secret")
    totp_secret = models.CharField(max_length=64)
    verified_at = models.DateTimeField(null=True, blank=True)
    recovery_code_hashes = models.JSONField(default=list, blank=True)

    class Meta:
        db_table = "system_user_mfa_secret"


class PasswordResetToken(TimestampedUUIDModel):
    """One-time hashed token for password reset flows."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="password_reset_tokens")
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField(db_index=True)
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "system_password_reset_token"


class ApiKey(TenantScopedModel):
    """Institution-scoped machine-to-machine API key (hashed at rest)."""

    name = models.CharField(max_length=128)
    prefix = models.CharField(max_length=24, db_index=True)
    key_hash = models.CharField(max_length=64, unique=True)
    scopes = models.JSONField(default=list, blank=True)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="created_api_keys"
    )
    expires_at = models.DateTimeField(null=True, blank=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "system_api_key"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["institution", "is_active"], name="idx_apikey_inst_active"),
        ]
