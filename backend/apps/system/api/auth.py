from __future__ import annotations

from typing import Annotated
from uuid import UUID

import jwt
from asgiref.sync import sync_to_async
from django.conf import settings
from django_bolt import Router
from django_bolt.auth import AllowAny, IsAuthenticated
from django_bolt.param_functions import Depends
from django_bolt.types import Request

from apps.core.errors import UnauthorizedError
from apps.system.auth import (
    AuthActor,
    access_jwt_auth,
    extract_client_meta,
    is_refresh_token_revoked,
    resolve_actor,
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
    PasswordResetRequestIn,
    PasswordResetRequestOut,
    RefreshIn,
    SessionOut,
    TokenPairOut,
)
from apps.system.services import auth_service

auth_router = Router(prefix="/api/v1/auth", tags=["auth"])


@auth_router.post("/login", guards=[AllowAny()])
async def login(request: Request, payload: LoginIn) -> TokenPairOut:
    ip, ua = extract_client_meta(request)
    return await sync_to_async(auth_service.login_user)(payload, ip_address=ip, user_agent=ua)


@auth_router.post("/refresh", guards=[AllowAny()])
async def refresh(request: Request, payload: RefreshIn | None = None) -> TokenPairOut:
    token = payload.refresh_token.strip() if payload and payload.refresh_token else ""
    if not token:
        auth_header = (
            request.headers.get("authorization") or request.headers.get("Authorization") or ""
        )
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()
    if not token:
        raise UnauthorizedError("Refresh token is required")

    try:
        claims = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=["HS256"],
            leeway=60,
            options={"require": ["exp", "sub", "jti", "typ"]},
        )
    except jwt.PyJWTError as exc:
        raise UnauthorizedError(f"Invalid refresh token: {exc!s}") from exc

    if claims.get("typ") != "refresh" or not claims.get("jti"):
        raise UnauthorizedError("Token is not a valid refresh token")
    if await is_refresh_token_revoked(str(claims["jti"]), claims):
        raise UnauthorizedError("Refresh token has been revoked")

    ip, ua = extract_client_meta(request)
    return await sync_to_async(auth_service.refresh_tokens)(claims, ip_address=ip, user_agent=ua)


@auth_router.post("/logout", auth=[access_jwt_auth], guards=[IsAuthenticated()])
async def logout(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, str]:
    return await sync_to_async(auth_service.logout_session)(actor)


@auth_router.post("/logout-all", auth=[access_jwt_auth], guards=[IsAuthenticated()])
async def logout_all(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> dict[str, str]:
    return await sync_to_async(auth_service.logout_all_sessions)(actor)


@auth_router.get("/me", guards=[AllowAny()])
async def auth_me(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> AuthMeOut:
    return await sync_to_async(auth_service.get_auth_me)(actor)


@auth_router.post("/password/change", auth=[access_jwt_auth], guards=[IsAuthenticated()])
async def password_change(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: PasswordChangeIn,
) -> dict[str, str]:
    return await sync_to_async(auth_service.change_password)(actor, payload)


@auth_router.post("/password/reset-request", guards=[AllowAny()])
async def password_reset_request(
    request: Request, payload: PasswordResetRequestIn
) -> PasswordResetRequestOut:
    ip, _ = extract_client_meta(request)
    return await sync_to_async(auth_service.request_password_reset)(payload.email, ip_address=ip)


@auth_router.post("/password/reset-confirm", guards=[AllowAny()])
async def password_reset_confirm(payload: PasswordResetConfirmIn) -> dict[str, str]:
    return await sync_to_async(auth_service.confirm_password_reset)(payload)


@auth_router.post("/mfa/setup", auth=[access_jwt_auth], guards=[IsAuthenticated()])
async def mfa_setup(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> MfaSetupOut:
    return await sync_to_async(auth_service.setup_mfa)(actor)


@auth_router.post("/mfa/verify", auth=[access_jwt_auth], guards=[IsAuthenticated()])
async def mfa_verify(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: MfaVerifyIn,
) -> MfaVerifyOut:
    return await sync_to_async(auth_service.verify_and_enable_mfa)(actor, payload)


@auth_router.post("/mfa/disable", auth=[access_jwt_auth], guards=[IsAuthenticated()])
async def mfa_disable(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    payload: MfaDisableIn,
) -> dict[str, bool]:
    return await sync_to_async(auth_service.disable_mfa)(actor, payload)


@auth_router.get("/sessions", auth=[access_jwt_auth], guards=[IsAuthenticated()])
async def list_sessions(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> list[SessionOut]:
    return await sync_to_async(auth_service.list_sessions)(actor)


@auth_router.delete("/sessions/{session_id}", auth=[access_jwt_auth], guards=[IsAuthenticated()])
async def revoke_session(
    actor: Annotated[AuthActor, Depends(resolve_actor)],
    session_id: UUID,
) -> dict[str, str]:
    return await sync_to_async(auth_service.revoke_session)(actor, session_id)
