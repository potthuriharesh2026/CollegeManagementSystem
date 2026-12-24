from __future__ import annotations

from apps.system.models import Institution, Permission, Role, RolePermission

PERMISSION_CATALOG: tuple[tuple[str, str, str], ...] = (
    # Module O — Administration & System
    ("system.institution.view", "system", "View institution details"),
    ("system.institution.manage", "system", "Create or update institution settings"),
    ("system.campus.view", "system", "View campuses"),
    ("system.campus.manage", "system", "Create, update, or deactivate campuses"),
    ("system.department.view", "system", "View departments"),
    ("system.department.manage", "system", "Create, update, or deactivate departments"),
    ("system.user.view", "system", "View tenant users"),
    ("system.user.manage", "system", "Create, update, or deactivate tenant users"),
    ("system.role.view", "system", "View roles and permissions"),
    ("system.role.manage", "system", "Manage roles, permissions, and user role assignments"),
    ("system.approval.view", "system", "View approval workflows and requests"),
    ("system.approval.submit", "system", "Submit approval requests"),
    ("system.approval.decide", "system", "Approve or reject workflow steps"),
    ("system.approval.manage", "system", "Configure approval workflows"),
    ("system.audit.view", "system", "View immutable audit logs"),
    ("system.document.view", "system", "View and download documents"),
    ("system.document.manage", "system", "Upload and soft-delete documents"),
    ("system.apikey.manage", "system", "Create, list, and revoke API keys"),
    ("system.backup.manage", "system", "Trigger and view tenant backup jobs"),
    ("system.dpdp.view", "system", "View DPDP consents and requests"),
    ("system.dpdp.manage", "system", "Manage DPDP consents and process data requests"),
    # Module N — Communication
    ("comm.circular.view", "communication", "View circulars and announcements"),
    ("comm.circular.manage", "communication", "Publish circulars and communication templates"),
    # Module B — Academic
    ("academic.view", "academic", "View academic programmes, courses, and calendars"),
    ("academic.manage", "academic", "Manage programmes, courses, curriculum, and regulations"),
    # Module F — Human Resources
    ("hr.view", "hr", "View employee records, attendance, and leave"),
    ("hr.manage", "hr", "Manage HR, recruitment, attendance, leave, and payroll"),
    # Module E — Finance
    ("finance.view", "finance", "View fee structures, invoices, receipts, and ledger"),
    ("finance.manage", "finance", "Manage fee structures, payments, refunds, and accounting"),
    # Module A — Admission & Students
    ("admission.view", "admission", "View enquiries, applications, and student records"),
    ("admission.manage", "admission", "Manage admissions, verification, and student enrolment"),
    # Module C — Teaching & Learning
    ("tl.view", "tl", "View timetables, materials, assignments, and progress"),
    ("tl.manage", "tl", "Manage timetables, attendance, materials, and assessments"),
    # Module D — Examination & Results
    ("exam.view", "exam", "View exam schedules, hall tickets, and published results"),
    ("exam.manage", "exam", "Manage exam sessions, marks entry, moderation, and publication"),
    # Module G — Campus Operations
    ("campus_ops.view", "campus_ops", "View campus facilities, library, hostel, and transport"),
    ("campus_ops.manage", "campus_ops", "Manage campus operations, library, hostel, and labs"),
    # Module H — Student Development
    ("student_dev.view", "student_dev", "View mentoring, grievances, and welfare records"),
    ("student_dev.manage", "student_dev", "Manage counselling, grievances, and discipline"),
    # Module I — Placement
    ("placement.view", "placement", "View placement drives, internships, and offers"),
    ("placement.manage", "placement", "Manage employers, placement drives, and offers"),
    # Module J — Research
    ("research.view", "research", "View grants, publications, patents, and PhD scholars"),
    ("research.manage", "research", "Manage research projects, publications, and PhD tracking"),
    # Module K — Graduation
    ("graduation.view", "graduation", "View clearance, certificates, and convocation"),
    ("graduation.manage", "graduation", "Manage clearance, certificates, and convocation"),
    # Module L — Alumni
    ("alumni.view", "alumni", "View alumni directory, events, and mentorship"),
    ("alumni.manage", "alumni", "Manage alumni engagement and donations"),
    # Module M — Accreditation
    ("accreditation.view", "accreditation", "View NAAC/NBA/IQAC/AISHE submissions"),
    ("accreditation.manage", "accreditation", "Manage accreditation cycles, metrics, and evidence"),
)


def ensure_permissions_seeded() -> list[Permission]:
    """Idempotently ensure all platform permission catalog entries exist."""
    existing = {perm.code: perm for perm in Permission.objects.all()}
    to_create: list[Permission] = []
    for code, module, description in PERMISSION_CATALOG:
        if code not in existing:
            to_create.append(Permission(code=code, module=module, description=description))
    if to_create:
        Permission.objects.bulk_create(to_create, ignore_conflicts=True)
    return list(Permission.objects.all())


def seed_institution_default_roles(institution: Institution) -> Role:
    """Create default INSTITUTION_ADMIN role with all permissions for a new institution."""
    perms = ensure_permissions_seeded()
    admin_role, _ = Role.objects.get_or_create(
        institution=institution,
        code="INSTITUTION_ADMIN",
        defaults={
            "name": "Institution Administrator",
            "description": "Full administrative access within the institution",
            "is_system_role": True,
            "is_active": True,
        },
    )
    existing_perm_ids = set(
        RolePermission.objects.filter(institution=institution, role=admin_role).values_list(
            "permission_id", flat=True
        )
    )
    missing = [
        RolePermission(institution=institution, role=admin_role, permission=perm)
        for perm in perms
        if perm.id not in existing_perm_ids
    ]
    if missing:
        RolePermission.objects.bulk_create(missing, ignore_conflicts=True)
    return admin_role
