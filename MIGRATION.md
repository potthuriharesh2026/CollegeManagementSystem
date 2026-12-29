# MIGRATION.md — Next.js to Django Templates + django-bolt

> **Branch:** `feat/django-templates` (backup of original Next.js + backend preserved on `backup/nextjs-frontend` and `origin/backup/nextjs-frontend`).
> **Status:** Pre-migration discovery complete. Waiting for approval before changing application code.

---

## 1. Baseline Checks (Recorded Before Any Code Changes)

- **Python / Tools:** `backend/.venv/Scripts/python.exe` (Python 3.12+), `ruff`, `pytest`, `django-bolt==0.14.0`
- **`ruff check .`:** **26 pre-existing errors** (do not add any new ones):
  - `14` × `RUF100` unused `noqa` (e.g., `config/api.py`)
  - `8` × `RUF059` unused unpacked variable (e.g., `apps/portal/api_academics_roles.py`)
  - `1` × `S105` hardcoded password string
  - `1` × `E501` line too long (`apps/core/tests/test_rls_postgres.py:79`)
  - `1` × `RUF043` pytest `match=` pattern (`apps/system/tests/test_rbac_hardening.py:46`)
  - `1` × `RUF022` unsorted `__all__` (`apps/system/models/__init__.py:24`)
- **`ruff format --check .`:** **11 files would be reformatted**, 194 already formatted.
- **No-DB pytest check:**
  - `apps/core/tests/test_route_auth_audit.py::test_all_non_public_routes_enforce_auth` — **FAIL (pre-existing)**: `['POST /api/auth/login']` missing from `EXPLICIT_PUBLIC_PATHS`.
  - `apps/core/tests/test_core_primitives.py` — **3 ERRORs** (requires PostgreSQL DB).
  - `apps/system/tests/test_auth_token_validation.py` + `apps/system/tests/test_rbac_hardening.py` — **10 PASSED** without DB.

---

## 2. Verified `django-bolt==0.14.0` Capabilities (Probe Results)

Tested directly in `scratch/probe_bolt.py` with `DATABASES = {}` and `SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"`:

| Capability | API Used | Probe Result |
| :--- | :--- | :--- |
| Template rendering | `django_bolt.shortcuts.render` + `TemplateResponse` | **PASS** — renders Django templates with `{% csrf_token %}` and `messages` |
| Router-scoped middleware | `Router(middleware=[DjangoMiddlewareStack([SessionMiddleware, CsrfViewMiddleware, MessageMiddleware])])` | **PASS** — `/api/ping` POST succeeded (200) with no CSRF token and `has_session=False`, zero cookies set |
| Signed-cookie sessions (no DB) | `SESSION_ENGINE = "signed_cookies"` | **PASS** — session persisted across requests (`sessionid` cookie set & read) |
| CSRF enforcement | `CsrfViewMiddleware` | **PASS** — POST without token returned `403`; POST with valid token returned `200` |
| Form parsing | `Annotated[str, Form()]` | **PASS** — parsed form field with CSRF token |
| File uploads | `Annotated[UploadFile, File()]` | **PASS** — multipart upload received (`filename`, bytes read) |
| Static file serving | Native Rust static handler via `STATIC_URL` + `STATICFILES_DIRS` | **PASS** — `GET /static/app.css` returned `200` even in `TestClient` |

No upgrade or workaround is required for `django-bolt==0.14.0`.

> **Note on `GET /` conflict:** Currently [backend/config/api.py](file:///c:/Users/WIN%2010/OneDrive/Desktop/CollegeMS/CollegeManagementSystem/backend/config/api.py) defines `api_root()` returning JSON at `GET /`. To serve the web app at `/`, `api_root()` will need to move (e.g., to `/api/status` or `/api/root`) — to be confirmed in Phase 1.

---

## 3. Shared Layout, Components & Config Mapping

| Frontend Source (`frontend/src/`) | Target (`backend/apps/web/`) | Notes | Status |
| :--- | :--- | :--- | :--- |
| `styles/tokens.css` | `static/web/css/tokens.css` | Reuse verbatim | Pending |
| `app/globals.css` | `static/web/css/globals.css` | Reuse verbatim | Pending |
| `app/login/login.css` | `static/web/css/login.css` | Reuse verbatim | Pending |
| `app/icon.svg` | `static/web/img/icon.svg` | Reuse verbatim | Pending |
| `@fontsource/inter` | `static/web/fonts/` | Self-hosted WOFF2 | Pending |
| `lucide-react` | `static/web/vendor/` / inline SVG macro | No Node/React | Pending |
| (new) HTMX + Alpine.js | `static/web/vendor/{htmx.min.js,alpine.min.js}` | Vendored locally | Pending |
| `app/layout.tsx` | `templates/web/base.html` | Base HTML shell, CSS, HTMX CSRF header | Pending |
| `app/error.tsx`, `app/not-found.tsx` | `templates/web/errors/{403,404,500}.html` | Phase 5 hardening | Pending |
| `components/layout/DashboardShell.tsx` | `templates/web/components/dashboard_shell.html` | Sidebar, topbar, module/tab frame | Pending |
| `components/layout/DataSections.tsx` | `templates/web/components/data_section.html` | Tables, KPI grids, cards | Pending |
| `components/layout/ActionForm.tsx` | `templates/web/components/action_form.html` | HTMX-submitted forms + validation | Pending |
| `components/shared/ApprovalPanel.tsx` | `templates/web/components/approval_panel.html` | Approval queues | Pending |
| `components/shared/WeeklyTimetable.tsx` | `templates/web/components/weekly_timetable.html` | Weekly grid | Pending |
| `components/shared/V1ResourceWorkspace.tsx` | `templates/web/components/v1_workspace.html` | Generic module CRUD workspace | Pending |
| `components/ui/Primitives.tsx` | `templates/web/components/primitives.html` | KPI cards, badges, page headers, modals | Pending |
| `config/roles.ts` | `auth.py` + `nav.py` | Role routes & labels | Pending |
| `config/v1Modules.ts` + `config/moduleScope.ts` | `nav.py` | Generic module definitions | Pending |
| `services/apiClient.ts` | `providers/base.py` + `providers/fixtures/` (+ `providers/orm/` in Phase 6) | Server-side provider interface; no localStorage JWT | Pending |

---

## 4. Route, Role & Page Mapping

| Route | Role / Access | Frontend Page & Components | Backend Handler (`apps/web/pages/`) | Templates (`templates/web/`) | Key API / Provider Source | Phase | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `/` | Public / Redirect | `app/page.tsx` | `pages/auth.py::root_redirect` | Redirect to `/login` or role dashboard | Session role | 1 | Pending |
| `/login` | Public | `app/login/page.tsx` | `pages/auth.py::login_page`, `login_submit` | `auth/login.html` | `POST /api/auth/login` | 1 | Pending |
| `/logout` | Authenticated | (in `DashboardShell`) | `pages/auth.py::logout_submit` | Redirect to `/login` | `POST /api/auth/logout` | 1 | Pending |
| `/password-reset` | Public / Auth | (new/reset flow) | `pages/auth.py::password_reset_*` | `auth/password_reset.html` | `auth` provider | 1 | Pending |
| `/student` | `student` | `student/page.tsx`, `config.ts`, 10 section components + sub-tabs (`attendance/`, `exams/`, `library/`, `profile/`) | `pages/student.py` | `student/*.html` | `/api/student/*` (overview, profile, academics, attendance, assignments, timetable, exams, results, fees, transport, hostel, library, certificates, leaves, requests, notifications, settings) | 2 | Pending |
| `/faculty` | `faculty` | `faculty/page.tsx`, `config.ts`, 8 components (`FacultyOverview`, `FacultyAttendance`, `FacultyFoundation`, `FacultyInstitutional`, `FacultyModuleView`, `FacultyShared`, `FacultySupport`, `FacultyTeaching`) | `pages/faculty.py` | `faculty/*.html` | `/api/faculty/*` (+ 2 confirmed gaps below) | 3 | Pending |
| `/hod` | `hod` | `hod/page.tsx`, `config.ts`, 5 components (`HodOverview`, `HodAcademic`, `HodAdmin`, `HodModuleView`, `HodMonitoring`) | `pages/hod.py` | `hod/*.html` | `/api/hod/*` (+ 2 confirmed gaps below) | 3 | Pending |
| `/academic-admin` | `academic_admin` | `academic-admin/page.tsx`, `config.ts`, `AcademicAdminOverview.tsx` | `pages/academic_admin.py` | `academic_admin/*.html` | `/api/academic-admin/*` (courses, subjects, batches, allocations, notices, timetable, dashboard) | 4 | Pending |
| `/accountant` | `accountant` | `accountant/page.tsx`, `config.ts`, `AccountantOverview.tsx` | `pages/accountant.py` | `accountant/*.html` | `/api/accountant/*` (dashboard, fee-structure, fees/verify, payments/reverse, expenses, payroll/disburse) | 4 | Pending |
| `/exam-controller` | `exam_controller` | `exam-controller/page.tsx`, `config.ts`, `ExamControllerOverview.tsx` | `pages/exam_controller.py` | `exam_controller/*.html` | `/api/exam-controller/*` (registrations, hall-tickets, seating, rooms, duties, incidents, results, registration-window, exams) | 4 | Pending |
| `/library` | `library` | `library/page.tsx`, `config.ts`, `LibraryOverview.tsx` | `pages/library.py` | `library/*.html` | `/api/library/*` (dashboard, fines) | 4 | Pending |
| `/naac` | `naac` | `naac/page.tsx`, `config.ts`, `NaacOverview.tsx` | `pages/naac.py` | `naac/*.html` | `/api/naac/*` (dashboard, cycles, evidence, evidence/{id}/verify) | 4 | Pending |
| `/non-teaching` | `non_teaching_staff` | `non-teaching/page.tsx`, `config.ts`, `NonTeachingOverview.tsx` | `pages/non_teaching.py` | `non_teaching/*.html` | `/api/non-teaching/*` (dashboard, transport, hostel, report) | 4 | Pending |
| `/parent` | `parent` | `parent/page.tsx`, `config.ts`, `ParentOverview.tsx` | `pages/parent.py` | `parent/*.html` | `/api/parent/*` (children, transport, hostel, enquiry, ptm) | 4 | Pending |
| `/principal` | `principal` | `principal/page.tsx`, `config.ts`, `PrincipalOverview.tsx` | `pages/principal.py` | `principal/*.html` | `/api/principal/*` (dashboard, circular, results publish) | 4 | Pending |
| `/super-admin` | `super_admin` | `super-admin/page.tsx`, `config.ts`, `SuperAdminOverview.tsx` | `pages/super_admin.py` | `super_admin/*.html` | `/api/super-admin/*` (institution profile, departments, staff/student accounts) | 4 | Pending |
| `/workflows` | Authenticated | `workflows/page.tsx` | `pages/workflows.py` | `workflows/*.html` | `/api/workflows/*` | 4 | Pending |
| `/api/v1` module workspaces | Role-gated per `v1Modules.ts` | `V1ResourceWorkspace.tsx` | `pages/v1_modules.py` | `components/v1_workspace.html` | `/api/v1/{module}/*` | 4 | Pending |

---

## 5. Confirmed Frontend / Backend API Gaps

Static cross-check scanned **137 backend portal routes** against **131 unique non-v1 frontend `/api/*` paths**. Exactly **4 unmatched paths** were found (0 other missing paths):

| # | Frontend Call | Location | Backend Closest Match | Proposed Fix (Pending Approval) |
| :-: | :--- | :--- | :--- | :--- |
| 1 | `GET /api/hod/transport` | `HodAdmin.tsx:437` (silently swallowed with `.catch(() => null)`) | `GET /api/non-teaching/transport`, `GET /api/parent/transport`, `GET /api/student/transport` | **Do not invent backend route.** In Phase 3 fixture provider, decide whether to include read-only department transport overview in `hod` dashboard payload (`data.transport_overview`, which `HodAdmin.tsx` already reads!) or add a scoped read-only `GET /api/hod/transport` in Phase 6. |
| 2 | `GET /api/hod/hostel` | `HodAdmin.tsx:438` (silently swallowed with `.catch(() => null)`) | `GET /api/non-teaching/hostel`, `GET /api/parent/hostel`, `GET /api/student/hostel` | **Same as #1:** `HodAdmin.tsx` already falls back to `data.hostel_overview`; confirm whether to keep inside HOD dashboard data or add a scoped endpoint in Phase 6. |
| 3 | `POST /api/faculty/naac` | `FacultyInstitutional.tsx:56` (`{ cycle_id, criterion, title }`) | `POST /api/naac/evidence`, `POST /api/hod/naac/{ev_id}/decide` | Reuse the NAAC evidence submission service in Phase 6 (and model a fixture action returning `{ ok: true, id, status: "Submitted" }` in Phase 3), or point faculty evidence submission to the agreed endpoint. |
| 4 | `POST /api/faculty/assignments/evaluate` | `FacultyTeaching.tsx:163` (`{ submission_id, marks, grade, feedback, status, published, resubmission_deadline }`) | None in `apps/portal/` | Confirm whether to keep as a Phase 3 fixture action backed by the `apps/teaching` grading service in Phase 6 (no duplicate logic), or remove/adjust the UI fields to match existing teaching endpoints. |

---

## 6. Student Dashboard Sub-Tabs (Phase 2 Checklist)

`MODULES` (21 items from `frontend/src/app/(dashboards)/student/config.ts`):
Overview, My Profile (`ProfileReadOnly`), Academic Management, Study Materials & Quizzes, Attendance Management (`AttendanceCalculator`), Timetable (`WeeklyTimetable`), Assignments and Submissions, Examination Management (`EligibilityTab`, `HallTicketsTab`, `RequestsTab`), Results and Marks, Fees and Payments, Placements & Internships, Student Welfare & Grievances, Graduation & Alumni, Transport Management, Hostel Management, Library Management (`CatalogueTab`, `DigitalTab`, `HistoryFinesTab`, `IssuedTab`, `NoDuesTab`, `ReservationsTab`), Certificates and Documents (action: `stu-cert`), Leave Management (action: `stu-leave`), Requests and Complaints (action: `stu-req`), Notifications, Settings.

---

## 7. Phase Progress Log

- **Discovery & Verification:** Complete (`AGENTS.md` and `MIGRATION.md` created; `django-bolt==0.14.0` probed; 4 API gaps confirmed).
- **Phase 1 — Foundation:** **DONE** (`config/settings/nodb.py`, prod fail-fast guards, vendored HTMX 2.0.4 + Alpine.js 3.14.8 + self-hosted Inter WOFF2, reused `tokens.css`/`globals.css`/`login.css`/`icon.svg`, `base.html`, `dashboard_shell.html`, `/`, `/login`, `/logout`, `/password-reset`, `GET /api/status` moved from `/`, router-scoped Django middleware proven isolated from `/api` & `/api/v1`).
- **Phase 2 — Student Dashboard:** **DONE** (all 21 modules, attendance calculator via Alpine.js, exam sub-tabs, library sub-tabs, validated CSRF-protected actions `stu-cert`, `stu-leave`, `stu-req`).
- **Phase 3 — Faculty & HOD:** **DONE** (every sidebar tab implemented for `/faculty` — `overview`, `profile`, `subjects`, `timetable`, `attendance`, `assignments`, `materials`, `marks`, `research`, `naac`, `leaves`, `notifications` — and `/hod` — `overview`, `faculty`, `academics`, `attendance`, `results`, `approvals`, `naac`, `resources`, `notices` — with validated CSRF-protected forms).
- **Phase 4 — Remaining Roles, Workflows & v1 Modules:** **DONE** (every sidebar tab + action form implemented across all 9 remaining roles: `academic_admin`, `accountant`, `exam_controller`, `library`, `naac`, `non_teaching_staff`, `parent` with enquiry + PTM, `principal`, `super_admin`; plus `/workflows` approve/reject action and `/modules/{slug}` create action with RBAC 403/404 enforcement).
- **Phase 5 — Hardening (No-DB Scope):** **DONE** (`403`/`404`/`500` templates, baseline security headers `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`, skip link, responsive table scroll, mobile sidebar drawer).
- **Phase 6 — Database & Real Auth (Code Ready; DB Server Offline):**
  - Implemented `DatabaseWebAuthBackend` in `backend/apps/web/auth.py` (real `User` model password check, role loading via `load_user_roles_and_permissions` + `resolve_portal_role`, `token_version` revocation, real password reset via `auth_service`, HttpOnly signed-cookie sessions — zero demo accounts).
  - Implemented `OrmPortalProvider` in `backend/apps/web/providers/orm/provider.py` (reads/writes real PostgreSQL models inside `tenant_atomic(UUID(tenant_id))` under RLS — zero hardcoded/demo rows).
  - Wrapped all auth/provider calls in `apps/web/pages/*.py` with `sync_to_async` so sync ORM never runs directly inside async handlers.
  - Updated `backend/config/settings/local.py` to disable demo auth and fixtures (`DEMO_AUTH_ENABLED = False`, `USE_FIXTURE_PROVIDERS = False`), automatically activating `DatabaseWebAuthBackend` + `OrmPortalProvider`.
  - **Blocked on DB connectivity:** PostgreSQL at `127.0.0.1:5432` was not running (`Connection refused`), so live DB migrations/RLS checks and DB integration tests cannot execute until PostgreSQL or Supabase `DATABASE_URL` is started/provided.
- **Consolidation after pulling `origin/main` (`fe7d8fc`):** **DONE**
  - Ported `400.html` into `backend/apps/web/templates/web/errors/400.html`.
  - Reviewed team's `exam-controller.js` and recorded all endpoints for Phase 6 ORM wiring (including `marks/verify` and `revaluations/{id}/decide`).
  - Removed duplicate `frontend/` folder locally so **`backend/apps/web/`** is the single Django + `django-bolt` source of truth (zero `localStorage` JWT, zero external CDNs, full CSRF + HttpOnly sessions). Team's original commits remain in `origin/main` history and `backup/nextjs-frontend` is untouched.
  - Updated `backend/apps/core/tests/test_route_auth_audit.py` to include `/api/status`, `/api/auth/login`, `/login`, `/logout`, `/password-reset`, and session-guarded `apps.web.pages.*` handlers.

### Latest Automated Verification (No-DB Mode)
- `manage.py check` (`DJANGO_SETTINGS_MODULE=config.settings.nodb`): **0 issues**.
- `pytest --no-cov apps/web/tests/test_web_portal.py apps/core/tests/test_route_auth_audit.py apps/system/tests/test_auth_token_validation.py apps/system/tests/test_rbac_hardening.py`: **19 passed in 4.19s**.
- `ruff check apps/web config/settings/nodb.py apps/core/tests/test_route_auth_audit.py`: **All checks passed (0 errors)**.
- Live server probe (`http://127.0.0.1:8000`): `GET /login` → **200**, `GET /api/status` → **200**.
