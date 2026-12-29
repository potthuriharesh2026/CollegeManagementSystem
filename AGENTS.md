# AGENTS.md — Django Templates Migration Rules

## Goal
Replace the Next.js app in `frontend/` with server-rendered Django templates served by the existing `django-bolt==0.14.0` app in `backend/`. The final system has no Next.js, React, or Node server.

## Verified Stack
- Python 3.12+ (`.venv` in `backend/.venv`), Django 5.2, `django-bolt==0.14.0`, `msgspec`, PostgreSQL with RLS (`apps/core/rls.py`, `tenant_atomic`, `select_for_update`), Redis, Celery, S3/MinIO.
- Domain apps in `backend/apps/`, wired in `config/api.py`.
  - Portal endpoints: `apps/portal/` under `/api` (137 routes verified).
  - Module endpoints: under `/api/v1`.
- Frontend (`frontend/`): Next.js 15 / React 19 (88 `.ts/.tsx` files), `services/apiClient.ts`, `DashboardShell.tsx`, `config/v1Modules.ts`, `V1ResourceWorkspace.tsx`.
- Roles (12 + shared): `student`, `faculty`, `hod`, `academic_admin`, `principal`, `parent`, `naac`, `library`, `super_admin`, `non_teaching_staff`, `exam_controller`, `accountant`, plus `workflows`.

## Hard Exclusions
- Do **not** read `node_modules/`, `.next/`, or any `.env` file.
- Do **not** delete `frontend/` until explicitly approved by the user.

## Engineering Rules
1. **No database until Phase 6**: no SQLite, PostgreSQL, or Supabase. Use `config/settings/nodb.py` with `DATABASES = {}` and signed-cookie sessions. Run no `migrate`. Do not ask for credentials.
2. **Preserve backend contracts**: keep models, migrations, services, RLS, and existing `/api` and `/api/v1` contracts unchanged. Do not remove JWT auth for API clients.
3. **Provider interface (`apps/web/providers/`)**:
   - Page handlers get data only through providers.
   - Phase 1–5 providers return fixtures matching the exact response shapes of existing endpoints. Fixture actions validate input and return realistic success/error results.
   - Phase 6 providers call existing services. Do not duplicate business logic and do not call our own API over HTTP.
4. **Async & template hygiene**: sync ORM code must not run directly inside async handlers. Templates run no queries.
5. **Session & CSRF security**:
   - Pages use HttpOnly session cookies, never tokens in `localStorage`.
   - CSRF on every unsafe request.
   - Django template autoescaping stays on.
   - Enforce role and tenant checks on the server for every page, partial, and action. Hiding a menu item is not enough.
6. **Middleware scoping**: apply `SessionMiddleware`, `CsrfViewMiddleware`, and `MessageMiddleware` via router-level `DjangoMiddlewareStack` on web routers only, leaving `/api` and `/api/v1` untouched.
7. **Auth isolation**:
   - Demo logins exist only in nodb/dev settings. Production startup must fail if fake auth or fixtures are enabled.
   - In nodb mode do not use `authenticate()`, `login()`, database users, or `django.contrib.admin`. Fake auth stores only a demo user id and role in the signed session, behind the same interface Phase 6 will implement with real users (including logout, expiry, and token-version revocation).
8. **Frontend stack**: HTMX and Alpine.js vendored into `static/web/vendor/`. Self-host Inter font and icons. Reuse `globals.css`, `tokens.css`, and `login.css`. Keep the same URLs, design, text, validation, and behaviour.
9. **No external service dependencies in nodb mode**: pages must not depend on Redis, Celery, S3, or ClamAV; use stubs.

## Code Standards
- Follow `pyproject.toml`: Python 3.12, line length 100, ruff lint/format rules (`E, F, I, UP, B, SIM, S, DJ, RUF`).
- Type hints on all new functions; `msgspec.Struct` for provider inputs and outputs.
- Follow installed `django-bolt==0.14.0` conventions: `Router` per role, async handlers, typed parameters, dependencies/guards for auth.
- Small modules and shared template components; no duplicated markup or logic.
- No bare `except`, silent failures, TODOs, or placeholder pages in finished work.
- Every handler has tests for: success, invalid input, anonymous, and wrong role.
- Commit after each phase. Do not disable lint rules or tests to make checks pass.

## Target Structure
```text
backend/apps/web/
  pages/        # one module per role
  providers/    # base.py, fixtures/, orm/
  auth.py       # session auth and role guards
  nav.py        # menus and module config ported from v1Modules.ts
  templates/web/{base.html,components/,<role>/}
  static/web/{css,js,vendor,fonts}/
  tests/
```

## Phases (one phase per instruction, report and stop)
1. **Foundation**: `nodb.py` settings, static files, base layout, shared components, `DashboardShell`, login, logout, password reset, role redirects.
2. **Student dashboard**, every tab.
3. **Faculty and HOD**.
4. **Remaining roles, workflows, and generic `/api/v1` module screens**, one role at a time.
5. **Hardening**: error pages, security headers, logging, health checks, accessibility, mobile layout, Docker, compose, CI, README.
6. **DATABASE** (stop and wait for user approval): connect Supabase STAGING via `DATABASE_URL`, verify app role cannot bypass RLS, review migrations, implement ORM providers and real session auth, run existing + new integration tests (tenant isolation, role access). Note: `config/settings/test.py` uses `POSTGRES_TEST_*` variables pointing only at a disposable database.

## Verification After Every Phase / Role
- Run server, `ruff check`, `ruff format --check`, `manage.py check`, and no-db tests.
- Open each page in the browser at desktop and mobile widths and compare with Next.js.
- Test each form/action, an unauthorized role, and a missing CSRF token.
- Update `MIGRATION.md` and report passed, failed, and unverified items.
- Never mark anything done that has not been run. Do not call the app production ready until Phase 6 passes.
