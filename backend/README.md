# College Management System — Administration Backend (`cmbackend`)

End-to-end Administration backend (Modules **A–O**) built as a modular monolith with **Django 5.2 LTS**, **django-bolt (`0.14.0`)**, **msgspec**, **PostgreSQL (with Row-Level Security)**, **Redis + Celery**, and **MinIO (S3-compatible storage)**.

Non-Administration modules (**P–U**) are out of scope and consume versioned `/api/v1` interfaces exposed by this backend.

## Implemented Modules (A–O)

| Module | Django App | API Prefix | Key Capabilities |
| :--- | :--- | :--- | :--- |
| **O — Administration & System** | `apps.system` | `/api/v1/auth`, `/api/v1/system` | Institutions, campuses, departments, JWT + refresh rotation + reuse detection, TOTP MFA, RBAC, multi-step approvals, immutable audit logs, document upload + malware scan + S3 URLs, scoped API keys, backups, DPDP consent/erasure |
| **N — Communication** | `apps.communication` | `/api/v1/communication` | Circulars, templates, multi-channel adapters (Email/SMS/WhatsApp/Push/In-App), retries, opt-out & DPDP consent enforcement, outbox integration |
| **B — Academic** | `apps.academic` | `/api/v1/academic` | Programmes, grading regulations, academic years/semesters, courses, curriculum mapping, offerings, capacity-enforced registration |
| **F — Human Resources** | `apps.hr` | `/api/v1/hr` | Employees, recruitment/hiring, attendance, leave policies/balances, payroll runs/payslips, performance reviews, exit clearance |
| **E — Finance** | `apps.finance` | `/api/v1/finance` | Fee heads/structures, student accounts/invoices, idempotent payments, HMAC-verified gateway webhooks, receipts, refunds, double-entry ledger, budgets, bank reconciliation |
| **A — Admission & Students** | `apps.admission` | `/api/v1/admission` | Intake cycles, enquiries, applications, entrance scores, merit lists, document verification, enrolment + student/guardian records |
| **C — Teaching & Learning** | `apps.teaching` | `/api/v1/teaching` | Classrooms, conflict-checked timetable slots, sessions, attendance %, materials, assignments/grading, auto-graded quizzes, course feedback |
| **D — Examination & Results** | `apps.examination` | `/api/v1/exam` | Exam sessions/schedules, eligibility evaluation, hall tickets, marks entry/locking, SGPA/CGPA computation, publication, verifiable transcripts |
| **G — Campus Operations** | `apps.campus_ops` | `/api/v1/campus-ops` | Facilities & conflict-checked bookings, maintenance tickets, security visitor logs, library loans, hostel capacity allocation, transport routes/passes, lab inventory |
| **H — Student Development** | `apps.student_dev` | `/api/v1/student-dev` | Counselling, mentoring, grievances, anti-ragging incidents, disciplinary actions, surveys, welfare aid |
| **I — Placement** | `apps.placement` | `/api/v1/placement` | Employers, CGPA-gated placement drives, applications, offers/acceptance, internships |
| **J — Research** | `apps.research` | `/api/v1/research` | Sponsored grants, publications, patents, PhD scholar milestones |
| **K — Graduation** | `apps.graduation` | `/api/v1/graduation` | Multi-department no-dues clearance, convocation events, verifiable degree certificates |
| **L — Alumni** | `apps.alumni` | `/api/v1/alumni` | Alumni directory, mentorships, events, endowment donations |
| **M — Accreditation** | `apps.accreditation` | `/api/v1/accreditation` | NAAC/NBA/IQAC/AISHE cycles, metrics, verified evidence, automated IQAC audit reports |

## Local Setup

1. Copy environment variables:
   ```bash
   cp .env.example .env
   ```
2. Install dependencies with `uv`:
   ```bash
   uv sync
   ```
3. Start PostgreSQL, Redis, and MinIO:
   ```bash
   docker compose up -d postgres redis minio minio-init
   ```
4. Apply migrations (including PostgreSQL RLS policies) and run the `django-bolt` server:
   ```bash
   uv run python manage.py migrate
   uv run python manage.py runbolt --dev
   ```
5. API Documentation & Health:
   - OpenAPI / Swagger UI: `http://localhost:8000/docs`
   - OpenAPI JSON: `http://localhost:8000/docs/openapi.json`
   - Liveness: `http://localhost:8000/health`
   - Readiness: `http://localhost:8000/ready`

## Production Deployment Checklist

- Set `DJANGO_SETTINGS_MODULE=config.settings.prod` with a strong `DJANGO_SECRET_KEY` (>= 32 chars), explicit `ALLOWED_HOSTS`, and explicit `CORS_ALLOWED_ORIGINS`.
- Run migrations as the schema owner, and run `api`, `celery-worker`, and `celery-beat` under the non-superuser PostgreSQL `cm_app` role (`docker/postgres/init-rls.sql`) so PostgreSQL `FORCE ROW LEVEL SECURITY` stays active on every tenant table.
- Enable ClamAV (`docker compose --profile security up -d clamav`) and set `MALWARE_SCANNER_BACKEND=clamav`.
- Configure TLS termination in front of `django-bolt`, set `FINANCE_WEBHOOK_SECRET` for gateway HMAC verification, and schedule PostgreSQL + MinIO backups.

## Running Tests & Lint

```bash
uv run ruff check .
uv run ruff format --check .
uv run python manage.py makemigrations --check --dry-run
uv run pytest --cov=apps --cov-fail-under=85
```
