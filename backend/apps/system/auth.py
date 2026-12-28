from __future__ import annotations

import hashlib
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID, uuid4

import jwt
from asgiref.sync import sync_to_async
from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django_bolt.auth import JWTAuthentication, TokenPair, create_token_pair
from django_bolt.types import Request

from apps.core.errors import ForbiddenError, UnauthorizedError, ValidationDomainError
from apps.core.rls import tenant_atomic
from apps.system.models import (
    ApiKey,
    Institution,
    RolePermission,
    User,
    UserRoleAssignment,
    UserSession,
)


@dataclass(frozen=True, slots=True)
class AuthActor:
    """Resolved authenticated caller (user via JWT or integration via API key)."""

    user_id: UUID | None
    email: str
    institution_id: UUID | None
    is_platform_admin: bool
    permissions: frozenset[str]
    role_codes: frozenset[str]
    auth_type: Literal["jwt", "api_key"]
    session_id: UUID | None = None
    api_key_id: UUID | None = None
    ip_address: str = ""
    user_agent: str = ""

    def has_permission(self, permission: str) -> bool:
        return self.is_platform_admin or permission in self.permissions

    def require_permission(self, permission: str) -> None:
        if not self.has_permission(permission):
            raise ForbiddenError(f"Missing required permission: {permission}")


def hash_secret(raw_value: str) -> str:
    """Return hex SHA-256 hash for opaque tokens and API keys."""
    return hashlib.sha256(raw_value.encode("utf-8")).hexdigest()


def generate_api_key_material(institution_id: UUID) -> tuple[str, str, str]:
    """Return (raw_key, prefix, key_hash) embedding tenant ID so RLS stays strict on lookup."""
    raw_key = f"cmk_{institution_id.hex}_{secrets.token_urlsafe(24)}"
    prefix = raw_key[:18]
    return raw_key, prefix, hash_secret(raw_key)


def extract_client_meta(request: Request) -> tuple[str, str]:
    """Extract client IP and User-Agent from a Bolt request."""
    headers = request.headers or {}
    forwarded = headers.get("x-forwarded-for") or headers.get("X-Forwarded-For") or ""
    ip = (
        forwarded.split(",")[0].strip()
        if forwarded
        else (headers.get("x-real-ip") or headers.get("X-Real-IP") or "")
    )
    ua = (headers.get("user-agent") or headers.get("User-Agent") or "")[:255]
    return ip[:64], ua


def _check_token_revoked_sync(
    jti: str, claims: dict[str, Any], *, is_refresh: bool = False
) -> bool:
    sub = claims.get("sub")
    if not sub:
        return True
    try:
        user_id = UUID(str(sub))
    except ValueError:
        return True

    user = (
        User.objects.select_related("institution")
        .filter(id=user_id, is_active=True, deleted_at__isnull=True)
        .first()
    )
    if user is None:
        return True
    if user.institution is not None and user.institution.status != Institution.Status.ACTIVE:
        return True

    token_ver = int(claims.get("ver", 0))
    if user.token_version != token_ver:
        return True

    sid = claims.get("sid")
    if sid:
        try:
            session_id = UUID(str(sid))
        except ValueError:
            return True
        session = UserSession.objects.filter(id=session_id, user_id=user.id).first()
        if session is None or session.revoked_at is not None:
            return True
        if session.expires_at <= timezone.now():
            return True
        if is_refresh and str(session.refresh_jti) != str(jti):
            # Refresh token replay detected -> revoke entire token family immediately.
            UserSession.objects.filter(token_family_id=session.token_family_id).update(
                revoked_at=timezone.now(),
                revoked_reason="refresh_token_reuse",
            )
            return True
    return False


async def is_access_token_revoked(jti: str, claims: dict[str, Any]) -> bool:
    """Async revocation check used by access JWTAuthentication."""
    return await sync_to_async(_check_token_revoked_sync)(jti, claims, is_refresh=False)


async def is_refresh_token_revoked(jti: str, claims: dict[str, Any]) -> bool:
    """Async revocation check used by refresh JWTAuthentication."""
    return await sync_to_async(_check_token_revoked_sync)(jti, claims, is_refresh=True)


access_jwt_auth = JWTAuthentication(
    revoked_token_handler=is_access_token_revoked,
    require_jti=True,
)

refresh_jwt_auth = JWTAuthentication(
    token_type="refresh",  # noqa: S106
    revoked_token_handler=is_refresh_token_revoked,
    require_jti=True,
)


def load_user_roles_and_permissions(user: User) -> tuple[list[str], list[str]]:
    """Collect active role codes and permission codes for a user inside tenant RLS context."""
    if user.institution_id is None:
        return (["PLATFORM_ADMIN"] if user.is_platform_admin else []), []

    now = timezone.now()
    with tenant_atomic(user.institution_id):
        assignments = list(
            UserRoleAssignment.objects.select_related("role")
            .filter(
                institution_id=user.institution_id,
                user_id=user.id,
                is_active=True,
                role__is_active=True,
            )
            .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now))
        )
        role_ids = [item.role_id for item in assignments]
        role_codes = sorted({item.role.code for item in assignments})
        if not role_ids:
            return role_codes, []
        perm_codes = sorted(
            set(
                RolePermission.objects.filter(
                    institution_id=user.institution_id,
                    role_id__in=role_ids,
                ).values_list("permission__code", flat=True)
            )
        )
        return role_codes, perm_codes


def issue_session_tokens(
    user: User,
    *,
    ip_address: str = "",
    user_agent: str = "",
    method: str = "pwd",
    oat: int | None = None,
) -> tuple[TokenPair, UserSession]:
    """Mint a JWT TokenPair and persist the corresponding UserSession."""
    role_codes, perm_codes = load_user_roles_and_permissions(user)
    session_id = uuid4()
    access_ttl = int(getattr(settings, "JWT_ACCESS_EXPIRES_SECONDS", 900))
    refresh_ttl = int(getattr(settings, "JWT_REFRESH_EXPIRES_SECONDS", 604800))

    claims: dict[str, Any] = {
        "email": user.email,
        "institution_id": str(user.institution_id) if user.institution_id else None,
        "is_platform_admin": user.is_platform_admin,
        "roles": role_codes,
        "permissions": perm_codes,
        "sid": str(session_id),
    }

    pair = create_token_pair(
        user,
        access_ttl=access_ttl,
        refresh_ttl=refresh_ttl,
        claims=claims,
        method=method,
        version=user.token_version,
        oat=oat,
    )
    session = UserSession.objects.create(
        id=session_id,
        user=user,
        institution_id=user.institution_id,
        token_family_id=UUID(pair.refresh_claims["fam"]),
        refresh_jti=UUID(pair.refresh_claims["jti"]),
        token_version=user.token_version,
        ip_address=ip_address,
        user_agent=user_agent,
        expires_at=timezone.now() + timedelta(seconds=refresh_ttl),
    )
    return pair, session


def rotate_user_session(
    refresh_claims: dict[str, Any], *, ip_address: str = "", user_agent: str = ""
) -> TokenPair:
    """Rotate refresh token atomically with reuse detection and updated permissions."""
    sid_raw = refresh_claims.get("sid")
    jti_raw = refresh_claims.get("jti")
    sub_raw = refresh_claims.get("sub")
    if not sid_raw or not jti_raw or not sub_raw:
        raise UnauthorizedError("Invalid refresh token claims")

    with transaction.atomic():
        session = (
            UserSession.objects.select_for_update(of=("self",))
            .select_related("user", "user__institution")
            .filter(id=UUID(str(sid_raw)), user_id=UUID(str(sub_raw)))
            .first()
        )
        if (
            session is None
            or session.revoked_at is not None
            or session.expires_at <= timezone.now()
        ):
            raise UnauthorizedError("Session has expired or been revoked")
        if str(session.refresh_jti) != str(jti_raw):
            UserSession.objects.filter(token_family_id=session.token_family_id).update(
                revoked_at=timezone.now(),
                revoked_reason="refresh_token_reuse",
            )
            raise UnauthorizedError("Refresh token reuse detected; session family revoked")

        user = session.user
        if not user.is_active or user.deleted_at is not None:
            raise UnauthorizedError("User account is inactive")
        if user.institution is not None and user.institution.status != Institution.Status.ACTIVE:
            raise UnauthorizedError("Institution is suspended")
        if user.token_version != int(refresh_claims.get("ver", 0)):
            raise UnauthorizedError("Token version invalidated")

        role_codes, perm_codes = load_user_roles_and_permissions(user)
        access_ttl = int(getattr(settings, "JWT_ACCESS_EXPIRES_SECONDS", 900))
        refresh_ttl = int(getattr(settings, "JWT_REFRESH_EXPIRES_SECONDS", 604800))
        now_ts = int(time.time())
        oat = int(refresh_claims.get("oat", now_ts))

        extra_claims: dict[str, Any] = {
            "email": user.email,
            "institution_id": str(user.institution_id) if user.institution_id else None,
            "is_platform_admin": user.is_platform_admin,
            "roles": role_codes,
            "permissions": perm_codes,
            "sid": str(session.id),
        }
        new_access_jti = str(uuid4())
        new_refresh_jti = str(uuid4())
        base = {
            "sub": str(user.id),
            "iat": now_ts,
            "oat": oat,
            "ver": user.token_version,
            **extra_claims,
        }
        if "amr" in refresh_claims:
            base["amr"] = refresh_claims["amr"]
        access_claims = {**base, "typ": "access", "exp": now_ts + access_ttl, "jti": new_access_jti}
        new_refresh_claims = {
            **base,
            "typ": "refresh",
            "exp": now_ts + refresh_ttl,
            "jti": new_refresh_jti,
            "fam": str(session.token_family_id),
        }
        access_token = jwt.encode(access_claims, settings.SECRET_KEY, algorithm="HS256")
        refresh_token = jwt.encode(new_refresh_claims, settings.SECRET_KEY, algorithm="HS256")

        session.refresh_jti = UUID(new_refresh_jti)
        session.last_refreshed_at = datetime.now(UTC)
        session.expires_at = timezone.now() + timedelta(seconds=refresh_ttl)
        if ip_address:
            session.ip_address = ip_address
        if user_agent:
            session.user_agent = user_agent
        session.save(
            update_fields=[
                "refresh_jti",
                "last_refreshed_at",
                "expires_at",
                "ip_address",
                "user_agent",
                "updated_at",
            ]
        )
        return TokenPair(
            access_token=access_token,
            refresh_token=refresh_token,
            access_claims=access_claims,
            refresh_claims=new_refresh_claims,
        )


def _actor_from_claims(claims: dict[str, Any], request: Request) -> AuthActor:
    ip, ua = extract_client_meta(request)
    inst_raw = claims.get("institution_id")
    sid_raw = claims.get("sid")
    sub_raw = claims.get("sub")
    if not sub_raw:
        raise UnauthorizedError("Invalid token subject")
    return AuthActor(
        user_id=UUID(str(sub_raw)),
        email=str(claims.get("email", "")),
        institution_id=UUID(str(inst_raw)) if inst_raw else None,
        is_platform_admin=bool(claims.get("is_platform_admin", False)),
        permissions=frozenset(str(p) for p in (claims.get("permissions") or [])),
        role_codes=frozenset(str(r) for r in (claims.get("roles") or [])),
        auth_type="jwt",
        session_id=UUID(str(sid_raw)) if sid_raw else None,
        ip_address=ip,
        user_agent=ua,
    )


def _parse_api_key_institution(raw_key: str) -> UUID:
    parts = raw_key.split("_", 2)
    if len(parts) != 3 or parts[0] != "cmk":
        raise UnauthorizedError("Invalid or revoked API key")
    try:
        return UUID(parts[1])
    except ValueError as exc:
        raise UnauthorizedError("Invalid or revoked API key") from exc


def _authenticate_api_key_sync(raw_key: str, ip: str, ua: str) -> AuthActor:
    inst_id = _parse_api_key_institution(raw_key)
    key_hash = hash_secret(raw_key)
    with tenant_atomic(inst_id):
        api_key = (
            ApiKey.objects.select_related("institution")
            .filter(
                institution_id=inst_id,
                key_hash=key_hash,
                is_active=True,
                revoked_at__isnull=True,
            )
            .first()
        )
        if api_key is None:
            raise UnauthorizedError("Invalid or revoked API key")
        if api_key.expires_at is not None and api_key.expires_at <= timezone.now():
            raise UnauthorizedError("API key has expired")
        if api_key.institution.status != Institution.Status.ACTIVE:
            raise UnauthorizedError("Institution is suspended")

        ApiKey.objects.filter(id=api_key.id).update(last_used_at=timezone.now())
        return AuthActor(
            user_id=api_key.created_by_id,
            email=f"apikey:{api_key.prefix}",
            institution_id=api_key.institution_id,
            is_platform_admin=False,
            permissions=frozenset(str(s) for s in (api_key.scopes or [])),
            role_codes=frozenset(),
            auth_type="api_key",
            api_key_id=api_key.id,
            ip_address=ip,
            user_agent=ua,
        )


def _decode_bearer_sync(token: str) -> dict[str, Any]:
    try:
        claims = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=["HS256"],
            leeway=60,
            options={"require": ["exp", "sub", "jti", "typ"]},
        )
    except jwt.PyJWTError as exc:
        raise UnauthorizedError(f"Invalid bearer token: {exc!s}") from exc
    if claims.get("typ") == "refresh":
        raise UnauthorizedError("Refresh token cannot be used as access token")
    if claims.get("typ") != "access":
        raise UnauthorizedError("Token is not a valid access token")
    jti = claims.get("jti")
    if not jti or _check_token_revoked_sync(str(jti), claims, is_refresh=False):
        raise UnauthorizedError("Token has been revoked or session is inactive")
    return claims


async def resolve_actor(request: Request) -> AuthActor:
    """Resolve authenticated caller from Bolt JWT context, Bearer header, or X-API-Key."""
    ctx = getattr(request, "context", None) or {}
    claims = ctx.get("auth_claims")
    if isinstance(claims, dict) and claims.get("sub"):
        return _actor_from_claims(claims, request)

    headers = request.headers or {}
    auth_header = headers.get("authorization") or headers.get("Authorization") or ""
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        decoded = await sync_to_async(_decode_bearer_sync)(token)
        return _actor_from_claims(decoded, request)

    api_key_header = headers.get("x-api-key") or headers.get("X-API-Key") or ""
    if api_key_header.strip():
        raw_key = api_key_header.strip()
        if raw_key.lower().startswith("apikey "):
            raw_key = raw_key[7:].strip()
        ip, ua = extract_client_meta(request)
        return await sync_to_async(_authenticate_api_key_sync)(raw_key, ip, ua)

    raise UnauthorizedError("Authentication credentials were not provided")


def require_permission(permission: str) -> Callable[[Request], Any]:
    """Build a FastAPI/Bolt-style Depends callable enforcing a specific RBAC permission."""

    async def _dependency(request: Request) -> AuthActor:
        actor = await resolve_actor(request)
        actor.require_permission(permission)
        return actor

    return _dependency


def assert_self_or_manage(
    actor: AuthActor,
    target_user_id: UUID | None,
    manage_perm: str,
    *,
    label: str = "record",
) -> None:
    """Enforce ownership for self-service mutations unless caller holds manage permission."""
    if actor.is_platform_admin or manage_perm in actor.permissions:
        return
    if actor.user_id is None or target_user_id is None or target_user_id != actor.user_id:
        raise ForbiddenError(
            f"Permission '{manage_perm}' is required to act on another user's {label}"
        )


async def require_platform_admin(request: Request) -> AuthActor:
    """Dependency enforcing platform super-admin privileges."""
    actor = await resolve_actor(request)
    if not actor.is_platform_admin:
        raise ForbiddenError("Platform administrator privileges required")
    return actor


def resolve_target_institution(actor: AuthActor, institution_id: UUID | None = None) -> UUID:
    """Resolve and authorize the target institution UUID for a tenant-scoped operation."""
    if actor.is_platform_admin:
        target = institution_id or actor.institution_id
        if target is None:
            raise ValidationDomainError("institution_id is required for platform admin requests")
        return target

    if actor.institution_id is None:
        raise ForbiddenError("Caller is not bound to an institution")
    if institution_id is not None and institution_id != actor.institution_id:
        raise ForbiddenError("Cross-institution access is forbidden")
    return actor.institution_id
