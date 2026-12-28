from __future__ import annotations

import time
import uuid
from unittest.mock import patch

import jwt
import pytest
from django.conf import settings

from apps.core.errors import UnauthorizedError
from apps.system.auth import _decode_bearer_sync


def test_decode_bearer_requires_access_typ_and_mandatory_claims() -> None:
    now = int(time.time())
    base_claims = {
        "sub": str(uuid.uuid4()),
        "jti": str(uuid.uuid4()),
        "exp": now + 300,
    }

    # Missing typ must fail
    no_typ = jwt.encode(base_claims, settings.SECRET_KEY, algorithm="HS256")
    with pytest.raises(UnauthorizedError, match="Invalid bearer token"):
        _decode_bearer_sync(no_typ)

    # Missing exp must fail
    no_exp = jwt.encode(
        {"sub": base_claims["sub"], "jti": base_claims["jti"], "typ": "access"},
        settings.SECRET_KEY,
        algorithm="HS256",
    )
    with pytest.raises(UnauthorizedError, match="Invalid bearer token"):
        _decode_bearer_sync(no_exp)

    # Refresh token must be rejected
    refresh_tok = jwt.encode(
        {**base_claims, "typ": "refresh"}, settings.SECRET_KEY, algorithm="HS256"
    )
    with pytest.raises(UnauthorizedError, match="Refresh token cannot be used as access token"):
        _decode_bearer_sync(refresh_tok)

    # Arbitrary non-access typ must be rejected
    other_typ = jwt.encode(
        {**base_claims, "typ": "password_reset"}, settings.SECRET_KEY, algorithm="HS256"
    )
    with pytest.raises(UnauthorizedError, match="Token is not a valid access token"):
        _decode_bearer_sync(other_typ)

    # Valid access token passes when not revoked
    valid_access = jwt.encode(
        {**base_claims, "typ": "access"}, settings.SECRET_KEY, algorithm="HS256"
    )
    with patch("apps.system.auth._check_token_revoked_sync", return_value=False):
        decoded = _decode_bearer_sync(valid_access)
    assert decoded["typ"] == "access"
    assert decoded["sub"] == base_claims["sub"]
