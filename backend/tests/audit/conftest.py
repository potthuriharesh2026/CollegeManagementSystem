from __future__ import annotations

import pytest

from apps.core.ratelimit import clear_rate_limit


@pytest.fixture(autouse=True)
def _reset_auth_rate_limits():
    """Keep login/reset rate-limit counters isolated per test case."""
    for bucket in ("login_fail_ip", "login_fail_email", "pwd_reset_ip", "pwd_reset_email"):
        clear_rate_limit(bucket)
    yield
    for bucket in ("login_fail_ip", "login_fail_email", "pwd_reset_ip", "pwd_reset_email"):
        clear_rate_limit(bucket)
