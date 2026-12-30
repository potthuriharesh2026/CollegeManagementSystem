"""Comprehensive no-database tests for apps.web (Phases 1-5)."""

from __future__ import annotations

import os
import sys
import time
from typing import Any

import pytest
from django_bolt.testing import TestClient

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.nodb"

from apps.web.auth import (
    DEMO_ACCOUNTS,
    SESSION_KEY_EXPIRES,
    DemoWebAuthBackend,
)
from apps.web.nav import ROLE_MENUS, ROLE_ROUTES, STUDENT_NAV
from apps.web.providers.fixtures.store import reset_fixture_store
from config.api import api


@pytest.fixture(autouse=True)
def _clean_fixture_store() -> None:
    reset_fixture_store()


def _login(client: TestClient, email: str, password: str) -> Any:
    page = client.get("/login")
    assert page.status_code == 200
    csrf = page.cookies.get("csrftoken", "")
    assert csrf
    return client.post(
        "/login",
        data={"email": email, "password": password, "csrfmiddlewaretoken": csrf},
        headers={"X-CSRFToken": csrf},
        follow_redirects=False,
    )


def _csrf(client: TestClient, path: str = "/login") -> str:
    res = client.get(path)
    return res.cookies.get("csrftoken", "")


def test_api_status_and_isolation() -> None:
    with TestClient(api) as client:
        r_status = client.get("/api/status")
        assert r_status.status_code == 200
        assert r_status.json()["service"] == "cmbackend"
        assert "sessionid" not in r_status.cookies
        assert "csrftoken" not in r_status.cookies

        r_meta = client.get("/api/v1/meta")
        assert r_meta.status_code == 200
        assert r_meta.json()["status"] == "ok"


def test_static_assets_vendored(settings: Any) -> None:
    settings.DEBUG = True
    with TestClient(api) as client:
        for asset in (
            "/static/web/css/tokens.css",
            "/static/web/css/globals.css",
            "/static/web/css/login.css",
            "/static/web/css/fonts.css",
            "/static/web/css/web.css",
            "/static/web/js/app.js",
            "/static/web/vendor/htmx.min.js",
            "/static/web/vendor/alpine.min.js",
            "/static/web/fonts/inter-latin-400.woff2",
            "/static/web/img/icon.svg",
        ):
            r = client.get(asset)
            assert r.status_code == 200, f"Missing static asset: {asset}"


def test_auth_login_logout_csrf_and_security_headers() -> None:
    with TestClient(api) as client:
        # Anonymous root redirects to /login
        r_root = client.get("/", follow_redirects=False)
        assert r_root.status_code == 302
        assert r_root.headers["location"] == "/login"
        assert r_root.headers["x-frame-options"] == "DENY"
        assert r_root.headers["x-content-type-options"] == "nosniff"

        # Missing CSRF rejected
        r_no_csrf = client.post("/login", data={"email": "student@cms.edu", "password": "demo123"})
        assert r_no_csrf.status_code == 403

        # Wrong password returns 401
        r_bad = _login(client, "student@cms.edu", "wrong-password")
        assert r_bad.status_code == 401
        assert "Invalid email or password" in r_bad.text

        # Valid login redirects to /student and sets session cookie
        r_ok = _login(client, "student@cms.edu", "demo123")
        assert r_ok.status_code == 302
        assert r_ok.headers["location"] == "/student"
        assert "sessionid" in r_ok.cookies

        # Authenticated root redirects to /student
        r_root_auth = client.get("/", follow_redirects=False)
        assert r_root_auth.status_code == 302
        assert r_root_auth.headers["location"] == "/student"

        # Logout requires CSRF and clears session
        assert client.post("/logout", follow_redirects=False).status_code == 403
        csrf = _csrf(client, "/student")
        r_out = client.post(
            "/logout",
            data={"csrfmiddlewaretoken": csrf},
            headers={"X-CSRFToken": csrf},
            follow_redirects=False,
        )
        assert r_out.status_code == 302
        assert r_out.headers["location"] == "/login"
        assert client.get("/student", follow_redirects=False).status_code == 302


def test_password_reset_validation() -> None:
    with TestClient(api) as client:
        assert client.get("/password-reset").status_code == 200
        csrf = _csrf(client, "/password-reset")
        r_req_bad = client.post(
            "/password-reset",
            data={"step": "request", "email": "not-an-email", "csrfmiddlewaretoken": csrf},
            headers={"X-CSRFToken": csrf},
        )
        assert r_req_bad.status_code == 400
        r_req_ok = client.post(
            "/password-reset",
            data={"step": "request", "email": "student@cms.edu", "csrfmiddlewaretoken": csrf},
            headers={"X-CSRFToken": csrf},
        )
        assert r_req_ok.status_code == 200
        r_conf_bad = client.post(
            "/password-reset",
            data={
                "step": "confirm",
                "token": "short",
                "new_password": "123",
                "csrfmiddlewaretoken": csrf,
            },
            headers={"X-CSRFToken": csrf},
        )
        assert r_conf_bad.status_code == 400


def test_student_all_21_sections_and_subtabs() -> None:
    with TestClient(api) as client:
        # Anonymous blocked
        assert client.get("/student", follow_redirects=False).status_code == 302

        assert _login(client, "student@cms.edu", "demo123").status_code == 302
        for item in STUDENT_NAV:
            r = client.get(f"/student?section={item.slug}")
            assert r.status_code == 200, f"Student section failed: {item.slug}"
            assert "CollegeMS" in r.text

        # Exam sub-tabs
        for tab in ("eligibility", "hall-tickets", "requests"):
            assert client.get(f"/student?section=exams&tab={tab}").status_code == 200

        # Library sub-tabs
        for tab in ("catalogue", "issued", "reservations", "digital", "history-fines", "no-dues"):
            assert client.get(f"/student?section=library&tab={tab}").status_code == 200


def test_student_actions_and_csrf_and_validation() -> None:
    with TestClient(api) as client:
        assert _login(client, "student@cms.edu", "demo123").status_code == 302
        csrf = _csrf(client, "/student?section=certificates")

        # Missing CSRF rejected
        assert (
            client.post(
                "/student?section=certificates",
                data={"action": "stu-cert", "type": "Bonafide Certificate", "purpose": "Loan"},
            ).status_code
            == 403
        )

        # Invalid purpose -> 400
        r_bad = client.post(
            "/student?section=certificates",
            data={
                "action": "stu-cert",
                "type": "Bonafide Certificate",
                "purpose": "x",
                "csrfmiddlewaretoken": csrf,
            },
            headers={"X-CSRFToken": csrf},
        )
        assert r_bad.status_code == 400

        # Valid certificate request -> 200 and visible on page
        r_ok = client.post(
            "/student?section=certificates",
            data={
                "action": "stu-cert",
                "type": "Bonafide Certificate",
                "purpose": "Passport Renewal",
                "csrfmiddlewaretoken": csrf,
            },
            headers={"X-CSRFToken": csrf},
        )
        assert r_ok.status_code == 200
        assert "Passport Renewal" in r_ok.text

        # Valid leave request -> 200
        r_lv = client.post(
            "/student?section=leaves",
            data={
                "action": "stu-leave",
                "from_date": "2027-01-10",
                "to_date": "2027-01-12",
                "reason": "Medical appointment",
                "csrfmiddlewaretoken": csrf,
            },
            headers={"X-CSRFToken": csrf},
        )
        assert r_lv.status_code == 200
        assert "Medical appointment" in r_lv.text


def test_faculty_hod_and_wrong_role_enforcement() -> None:
    with TestClient(api) as client:
        assert _login(client, "faculty@cms.edu", "demo123").status_code == 302
        assert client.get("/faculty").status_code == 200
        assert client.get("/faculty?section=naac").status_code == 200
        assert client.get("/faculty?section=assignments").status_code == 200
        # Wrong role blocked with 403
        assert client.get("/student").status_code == 403
        assert client.get("/hod").status_code == 403

        csrf = _csrf(client, "/faculty?section=naac")
        r_ev = client.post(
            "/faculty?section=naac",
            data={
                "action": "fac-naac",
                "cycle_id": "NAAC-C3",
                "criterion": "Criterion II",
                "title": "CO-PO Mapping Evidence",
                "csrfmiddlewaretoken": csrf,
            },
            headers={"X-CSRFToken": csrf},
        )
        assert r_ev.status_code == 200
        assert "CO-PO Mapping Evidence" in r_ev.text

    with TestClient(api) as client:
        assert _login(client, "hod@cms.edu", "demo123").status_code == 302
        assert client.get("/hod").status_code == 200
        r_res = client.get("/hod?section=resources")
        assert r_res.status_code == 200
        assert "Transport Overview" in r_res.text
        assert "Hostel Overview" in r_res.text


def test_all_12_roles_workflows_and_v1_modules() -> None:
    for acc in DEMO_ACCOUNTS:
        with TestClient(api) as client:
            r_login = _login(client, acc.email, acc.password)
            assert r_login.status_code == 302
            expected_path = ROLE_ROUTES[acc.role]
            assert r_login.headers["location"] == expected_path
            assert client.get(expected_path).status_code == 200
            assert client.get("/workflows").status_code == 200

    # Module access RBAC check
    with TestClient(api) as client:
        assert _login(client, "student@cms.edu", "demo123").status_code == 302
        assert client.get("/modules/system").status_code == 403
        assert client.get("/modules/does-not-exist").status_code == 404

    with TestClient(api) as client:
        assert _login(client, "admin@cms.edu", "demo123").status_code == 302
        assert client.get("/modules/system").status_code == 200


def test_session_expiry_and_token_revocation() -> None:
    class _FakeSession(dict[str, Any]):
        def flush(self) -> None:
            self.clear()

    class _FakeReq:
        def __init__(self) -> None:
            self.session = _FakeSession()

    backend = DemoWebAuthBackend()
    req = _FakeReq()
    user = backend.sign_in(req, "student@cms.edu", "demo123")
    assert user is not None
    assert backend.get_current_user(req) is not None

    # Expired session is rejected and flushed
    req.session[SESSION_KEY_EXPIRES] = int(time.time()) - 10
    assert backend.get_current_user(req) is None
    assert not req.session

    # Token-version revocation invalidates active sessions
    user2 = backend.sign_in(req, "student@cms.edu", "demo123")
    assert user2 is not None
    backend.revoke_user_sessions(user2.id)
    assert backend.get_current_user(req) is None


def test_every_sidebar_section_across_all_12_roles() -> None:
    """Every nav item for all 12 roles must render a real page (no placeholder fallback)."""
    for acc in DEMO_ACCOUNTS:
        with TestClient(api) as client:
            assert _login(client, acc.email, acc.password).status_code == 302
            base_path = ROLE_ROUTES[acc.role]
            for item in ROLE_MENUS[acc.role]:
                r = client.get(f"{base_path}?section={item.slug}")
                assert r.status_code == 200, f"Failed: {acc.role} / {item.slug}"
                assert (
                    "Select a module from the sidebar." not in r.text
                ), f"Fallback placeholder hit for {acc.role} / {item.slug}"


def test_role_actions_workflows_and_v1_module_create() -> None:
    # Faculty new actions
    with TestClient(api) as client:
        assert _login(client, "faculty@cms.edu", "demo123").status_code == 302
        csrf = _csrf(client, "/faculty?section=materials")
        r_mat = client.post(
            "/faculty?section=materials",
            data={
                "action": "fac-material",
                "course": "CS301",
                "title": "Indexing Deep Dive",
                "kind": "PDF",
                "csrfmiddlewaretoken": csrf,
            },
            headers={"X-CSRFToken": csrf},
        )
        assert r_mat.status_code == 200
        assert "Indexing Deep Dive" in r_mat.text

    # HOD approval decision action
    with TestClient(api) as client:
        assert _login(client, "hod@cms.edu", "demo123").status_code == 302
        csrf = _csrf(client, "/hod?section=approvals")
        r_dec = client.post(
            "/hod?section=approvals",
            data={
                "action": "hod-decide",
                "request_id": "APV-112",
                "decision": "Approved",
                "csrfmiddlewaretoken": csrf,
            },
            headers={"X-CSRFToken": csrf},
        )
        assert r_dec.status_code == 200
        assert "Approved" in r_dec.text

    # Super Admin create department + v1 module create + workflow decision
    with TestClient(api) as client:
        assert _login(client, "admin@cms.edu", "demo123").status_code == 302
        csrf = _csrf(client, "/super-admin?section=departments")
        r_dept = client.post(
            "/super-admin?section=departments",
            data={
                "action": "sa-dept",
                "code": "DEPT-AI",
                "name": "Artificial Intelligence",
                "category": "Academic",
                "head": "Dr. Meera",
                "csrfmiddlewaretoken": csrf,
            },
            headers={"X-CSRFToken": csrf},
        )
        assert r_dept.status_code == 200
        assert "Artificial Intelligence" in r_dept.text

        r_wf = client.post(
            "/workflows",
            data={
                "action": "workflow-decide",
                "workflow_id": "WFL-01",
                "decision": "Approved",
                "csrfmiddlewaretoken": csrf,
            },
            headers={"X-CSRFToken": csrf},
        )
        assert r_wf.status_code == 200
        assert "WFL-01 marked Approved" in r_wf.text

        r_mod = client.post(
            "/modules/system",
            data={
                "name": "Quarterly Audit Check",
                "status": "Active",
                "csrfmiddlewaretoken": csrf,
            },
            headers={"X-CSRFToken": csrf},
        )
        assert r_mod.status_code == 200
        assert "Quarterly Audit Check" in r_mod.text


def test_strict_12_portal_isolation_and_foreign_section_404() -> None:
    """Verify no shared/cross-role modules leak and foreign sections return 404."""
    with TestClient(api) as client:
        for account in DEMO_ACCOUNTS:
            path = ROLE_ROUTES[account.role]
            assert _login(client, account.email, account.password).status_code == 302
            resp = client.get(path, follow_redirects=False)
            assert resp.status_code == 200
            assert 'href="/workflows"' not in resp.text
            assert 'href="/modules/' not in resp.text
            bad_sec = client.get(f"{path}?section=nonexistent-cross-module", follow_redirects=False)
            assert bad_sec.status_code == 404


# Ensure module exits cleanly when run directly
if __name__ == "__main__":
    sys.exit(pytest.main([__file__]))
