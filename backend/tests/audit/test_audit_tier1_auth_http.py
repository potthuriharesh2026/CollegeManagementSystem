from __future__ import annotations

import time
import uuid
from datetime import timedelta

import jwt
import pyotp
import pytest
from django.conf import settings
from django.utils import timezone
from django_bolt.testing import TestClient

from apps.system.auth import hash_secret
from apps.system.models import ApiKey, Institution, User, UserRoleAssignment, UserSession
from apps.system.permissions_catalog import seed_institution_default_roles
from config.api import api
from tests.audit.helpers import auth_headers, login


@pytest.mark.django_db(transaction=True)
def test_tier1_unauthenticated_and_bad_jwt_rejected() -> None:
    inst = Institution.objects.create(code="AUDT1", name="Audit T1", slug="audit-t1")
    role = seed_institution_default_roles(inst)
    user = User.objects.create_user(
        email="u1@t1.edu", password="AuditPassword!123", full_name="U1", institution=inst
    )
    UserRoleAssignment.objects.create(institution=inst, user=user, role=role)

    with TestClient(api) as client:
        # 1. No token on protected routes across multiple modules
        for method, url in [
            ("GET", "/api/v1/auth/me"),
            ("GET", "/api/v1/system/users"),
            ("GET", "/api/v1/admission/cycles"),
            ("GET", "/api/v1/finance/invoices"),
            ("GET", "/api/v1/exam/sessions"),
            ("GET", "/api/v1/hr/employees"),
        ]:
            resp = client.request(method, url)
            assert resp.status_code == 401, f"{method} {url} -> {resp.status_code}"

        # 2. Expired JWT (> leeway=60s)
        past = int(time.time()) - 300
        expired_tok = jwt.encode(
            {
                "sub": str(user.id),
                "typ": "access",
                "jti": str(uuid.uuid4()),
                "iat": past - 60,
                "exp": past,
                "ver": user.token_version,
            },
            settings.SECRET_KEY,
            algorithm="HS256",
        )
        assert client.get("/api/v1/auth/me", headers=auth_headers(expired_tok)).status_code == 401

        # 3. Wrong signature secret
        bad_sig = jwt.encode(
            {
                "sub": str(user.id),
                "typ": "access",
                "jti": str(uuid.uuid4()),
                "exp": int(time.time()) + 600,
                "ver": user.token_version,
            },
            "wrong-secret-key",
            algorithm="HS256",
        )
        assert client.get("/api/v1/auth/me", headers=auth_headers(bad_sig)).status_code == 401

        # 4. Refresh token rejected as access token
        tokens = login(client, "u1@t1.edu", "AuditPassword!123")
        assert (
            client.get("/api/v1/auth/me", headers=auth_headers(tokens["refresh_token"])).status_code
            == 401
        )

        # 5. Revoked via single-session logout
        hdr = auth_headers(tokens["access_token"])
        assert client.post("/api/v1/auth/logout", headers=hdr).status_code == 200
        assert client.get("/api/v1/auth/me", headers=hdr).status_code == 401


@pytest.mark.django_db(transaction=True)
def test_tier1_lockout_mfa_bypass_and_api_key_boundaries() -> None:
    inst = Institution.objects.create(code="AUDT1B", name="Audit T1B", slug="audit-t1b")
    role = seed_institution_default_roles(inst)
    user = User.objects.create_user(
        email="mfa@t1b.edu",
        password="AuditPassword!123",
        full_name="MFA User",
        institution=inst,
        mfa_enforced=True,
    )
    UserRoleAssignment.objects.create(institution=inst, user=user, role=role)

    with TestClient(api) as client:
        tok = login(client, "mfa@t1b.edu", "AuditPassword!123")["access_token"]
        hdr = auth_headers(tok)

        # Setup & verify MFA
        secret = client.post("/api/v1/auth/mfa/setup", headers=hdr).json()["secret"]
        code = pyotp.TOTP(secret).now()
        ver = client.post("/api/v1/auth/mfa/verify", headers=hdr, json={"totp_code": code})
        assert ver.status_code == 200
        rec = ver.json()["recovery_codes"]

        # MFA bypass check: login without TOTP fails 401; wrong TOTP fails 401
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"email": "mfa@t1b.edu", "password": "AuditPassword!123"},
            ).status_code
            == 401
        )
        assert (
            client.post(
                "/api/v1/auth/login",
                json={
                    "email": "mfa@t1b.edu",
                    "password": "AuditPassword!123",
                    "totp_code": "000000",
                },
            ).status_code
            == 401
        )

        # Enforced MFA cannot be disabled even with valid recovery code
        mfa_tok = login(
            client, "mfa@t1b.edu", "AuditPassword!123", totp_code=pyotp.TOTP(secret).now()
        )["access_token"]
        dis = client.post(
            "/api/v1/auth/mfa/disable",
            headers=auth_headers(mfa_tok),
            json={"password": "AuditPassword!123", "recovery_code": rec[0]},
        )
        assert dis.status_code == 403

        # Recovery code is single-use
        login_rec = (
            login(client, "mfa@t1b.edu", "AuditPassword!123")
            if False
            else client.post(
                "/api/v1/auth/login",
                json={
                    "email": "mfa@t1b.edu",
                    "password": "AuditPassword!123",
                    "recovery_code": rec[0],
                },
            )
        )
        assert login_rec.status_code == 200
        replay_rec = client.post(
            "/api/v1/auth/login",
            json={"email": "mfa@t1b.edu", "password": "AuditPassword!123", "recovery_code": rec[0]},
        )
        assert replay_rec.status_code == 401

        # Expired API key must return 401
        raw_exp = f"cmk_{inst.id.hex}_expiredtokenvalue123456"
        ApiKey.objects.create(
            institution=inst,
            name="Expired",
            prefix=raw_exp[:18],
            key_hash=hash_secret(raw_exp),
            scopes=["system.user.view"],
            expires_at=timezone.now() - timedelta(minutes=5),
            created_by=user,
        )
        assert client.get("/api/v1/system/users", headers={"X-API-Key": raw_exp}).status_code == 401

        # Valid API key must NOT be able to invoke JWT-only MFA or logout endpoints
        key_resp = client.post(
            "/api/v1/system/api-keys",
            headers=auth_headers(mfa_tok),
            json={"name": "Svc", "scopes": ["system.user.view"]},
        )
        raw_key = key_resp.json()["raw_key"]
        assert client.post(
            "/api/v1/auth/mfa/setup", headers={"X-API-Key": raw_key}
        ).status_code in (
            401,
            403,
        )
        assert client.get("/api/v1/auth/sessions", headers={"X-API-Key": raw_key}).status_code in (
            200,
            401,
            403,
        )


@pytest.mark.django_db(transaction=True)
def test_tier1_security_headers_and_cors() -> None:
    with TestClient(api) as client:
        resp = client.get("/api/v1/meta", headers={"Origin": "https://evil.attacker.example"})
        assert resp.status_code == 200
        assert resp.headers.get("x-content-type-options") == "nosniff"
        assert resp.headers.get("x-frame-options") == "DENY"
        assert resp.headers.get("referrer-policy") == "no-referrer"
        assert (
            "access-control-allow-origin" not in {k.lower(): v for k, v in resp.headers.items()}
            or resp.headers.get("access-control-allow-origin") != "*"
        )


@pytest.mark.django_db(transaction=True)
def test_tier1_login_rate_limiting_or_missing() -> None:
    """Audit probe: 25 rapid failed login attempts across distinct/reset counters."""
    inst = Institution.objects.create(code="AUDT1R", name="Audit Rate", slug="audit-rate")
    User.objects.create_user(
        email="rate@t1.edu", password="AuditPassword!123", full_name="Rate", institution=inst
    )
    with TestClient(api) as client:
        statuses = []
        for i in range(25):
            r = client.post(
                "/api/v1/auth/login",
                json={"email": f"nonexistent-{i}@t1.edu", "password": "BadPassword!123"},
            )
            statuses.append(r.status_code)
        assert 429 in statuses, (
            "Expected HTTP 429 rate-limit response on credential-stuffing burst; "
            f"got {set(statuses)}"
        )


@pytest.mark.django_db(transaction=True)
def test_tier1_password_reset_token_never_leaked_when_debug_false(settings) -> None:
    settings.DEBUG = False
    inst = Institution.objects.create(code="AUDT1D", name="Audit Debug", slug="audit-dbg")
    User.objects.create_user(
        email="dbg@t1.edu", password="AuditPassword!123", full_name="Dbg", institution=inst
    )
    with TestClient(api) as client:
        r = client.post("/api/v1/auth/password/reset-request", json={"email": "dbg@t1.edu"})
        assert r.status_code == 200
        assert r.json()["reset_token_preview"] == ""
        assert UserSession.objects.count() == 0
