"""Role routes, labels, per-portal template directories, and isolated portal menus."""

from __future__ import annotations

import msgspec


class NavItem(msgspec.Struct, frozen=True):
    """Single sidebar navigation entry."""

    slug: str
    label: str
    icon: str = "grid"
    badge: str = ""


class ModuleSpec(msgspec.Struct, frozen=True):
    """Generic /api/v1 module workspace metadata."""

    slug: str
    title: str
    code: str
    description: str
    allowed_roles: tuple[str, ...]
    columns: tuple[str, ...]


ROLE_ROUTES: dict[str, str] = {
    "student": "/student",
    "faculty": "/faculty",
    "hod": "/hod",
    "academic_admin": "/academic-admin",
    "principal": "/principal",
    "parent": "/parent",
    "naac": "/naac",
    "library": "/library",
    "super_admin": "/super-admin",
    "non_teaching_staff": "/non-teaching",
    "exam_controller": "/exam-controller",
    "accountant": "/accountant",
}

ROLE_LABELS: dict[str, str] = {
    "student": "Student",
    "faculty": "Faculty",
    "hod": "Head of Department",
    "academic_admin": "Academic Admin",
    "principal": "Principal",
    "parent": "Parent",
    "naac": "NAAC / IQAC",
    "library": "Library",
    "super_admin": "Super Admin",
    "non_teaching_staff": "Non-Teaching Staff",
    "exam_controller": "Examination Controller",
    "accountant": "Accountant",
    "shared": "Institutional Workflows",
}

STUDENT_NAV: tuple[NavItem, ...] = (
    NavItem("overview", "Overview", "home"),
    NavItem("profile", "My Profile", "user"),
    NavItem("academics", "Academic Management", "book"),
    NavItem("materials", "Study Materials & Quizzes", "file-text"),
    NavItem("attendance", "Attendance Management", "check-circle"),
    NavItem("timetable", "Timetable", "calendar"),
    NavItem("assignments", "Assignments and Submissions", "clipboard"),
    NavItem("exams", "Examination Management", "award"),
    NavItem("results", "Results and Marks", "bar-chart"),
    NavItem("fees", "Fees and Payments", "credit-card"),
    NavItem("placements", "Placements & Internships", "briefcase"),
    NavItem("welfare", "Student Welfare & Grievances", "shield"),
    NavItem("graduation", "Graduation & Alumni", "graduation-cap"),
    NavItem("transport", "Transport Management", "bus"),
    NavItem("hostel", "Hostel Management", "building"),
    NavItem("library", "Library Management", "book-open"),
    NavItem("certificates", "Certificates and Documents", "file"),
    NavItem("leaves", "Leave Management", "clock"),
    NavItem("requests", "Requests and Complaints", "message-square"),
    NavItem("notifications", "Notifications", "bell"),
    NavItem("settings", "Settings", "settings"),
)

FACULTY_NAV: tuple[NavItem, ...] = (
    NavItem("overview", "Overview", "home"),
    NavItem("profile", "My Profile", "user"),
    NavItem("subjects", "Assigned Subjects", "book"),
    NavItem("timetable", "Timetable", "calendar"),
    NavItem("attendance", "Mark Attendance", "check-circle"),
    NavItem("assignments", "Assignments & Evaluation", "clipboard"),
    NavItem("materials", "Study Materials & Quizzes", "file-text"),
    NavItem("marks", "Internal Marks", "bar-chart"),
    NavItem("mentoring", "Student Mentoring", "users"),
    NavItem("research", "Research & Publications", "award"),
    NavItem("naac", "NAAC Contributions", "shield"),
    NavItem("leaves", "Leave Requests", "clock"),
    NavItem("payslips", "My Payslips", "credit-card"),
    NavItem("notifications", "Notifications", "bell"),
)

HOD_NAV: tuple[NavItem, ...] = (
    NavItem("overview", "Overview", "home"),
    NavItem("faculty", "Department Faculty", "users"),
    NavItem("students", "Department Students", "graduation-cap"),
    NavItem("academics", "Curriculum & Allocation", "book"),
    NavItem("timetable", "Department Timetable", "calendar"),
    NavItem("attendance", "Attendance Monitoring", "check-circle"),
    NavItem("results", "Results Review", "bar-chart"),
    NavItem("approvals", "Approvals & Leaves", "clipboard"),
    NavItem("mentoring", "Mentoring Overview", "users"),
    NavItem("naac", "NAAC Verification", "shield"),
    NavItem("resources", "Labs, Inventory & Facilities", "building"),
    NavItem("placements", "Dept Placements & Drives", "briefcase"),
    NavItem("payslips", "My Payslips", "credit-card"),
    NavItem("notices", "Department Notices", "bell"),
)

ROLE_MENUS: dict[str, tuple[NavItem, ...]] = {
    "student": STUDENT_NAV,
    "faculty": FACULTY_NAV,
    "hod": HOD_NAV,
    "academic_admin": (
        NavItem("overview", "Overview", "home"),
        NavItem("admissions", "Admissions & Intake", "users"),
        NavItem("academic-years", "Academic Years", "calendar"),
        NavItem("courses", "Courses & Branches", "book"),
        NavItem("regulations", "Regulations", "shield"),
        NavItem("semesters", "Semesters", "clock"),
        NavItem("subjects", "Subjects", "file-text"),
        NavItem("curriculum", "Curriculum Mapping", "book-open"),
        NavItem("electives", "Elective Groups", "grid"),
        NavItem("enrollments", "Student Enrollments", "users"),
        NavItem("student-mapping", "Student Academic Mapping", "user"),
        NavItem("allocations", "Faculty Allocations", "clipboard"),
        NavItem("batches", "Sections & Batches", "users"),
        NavItem("calendar", "Academic Calendar", "calendar"),
        NavItem("timetable", "Master Timetable", "calendar"),
        NavItem("progression", "Semester Progression", "award"),
        NavItem("placements", "Placements & Drives", "briefcase"),
        NavItem("alumni", "Alumni Relations", "users"),
        NavItem("requests", "Academic Requests", "message-square"),
        NavItem("notices", "Academic Notices", "bell"),
    ),
    "accountant": (
        NavItem("overview", "Overview", "home"),
        NavItem("fee-structure", "Fee Structure", "credit-card"),
        NavItem("student-fees", "Student Fee Accounts", "users"),
        NavItem("payments", "Payment Verification", "check-circle"),
        NavItem("reversals", "Payment Reversals", "clock"),
        NavItem("concessions", "Concessions & Refunds", "file"),
        NavItem("expenses", "Institutional Expenses", "bar-chart"),
        NavItem("budgets", "Department Budgets", "building"),
        NavItem("ledger", "Ledger & Reconciliation", "file-text"),
        NavItem("procurement", "Purchase Orders", "clipboard"),
        NavItem("payroll", "Staff Payroll", "briefcase"),
    ),
    "exam_controller": (
        NavItem("overview", "Overview", "home"),
        NavItem("registration", "Registration Window", "calendar"),
        NavItem("exams", "Exam Sessions", "clipboard"),
        NavItem("eligibility", "Student Eligibility", "check-circle"),
        NavItem("hall-tickets", "Hall Tickets", "file"),
        NavItem("seating", "Seating Arrangement", "grid"),
        NavItem("duties", "Invigilation Duties", "users"),
        NavItem("marks", "Marks Moderation", "bar-chart"),
        NavItem("results", "Results Processing", "award"),
        NavItem("revaluation", "Revaluation & Recounting", "message-square"),
        NavItem("convocation", "Convocation & Degrees", "graduation-cap"),
        NavItem("incidents", "Incidents & Malpractice", "shield"),
    ),
    "library": (
        NavItem("overview", "Overview", "home"),
        NavItem("catalogue", "Book Catalogue", "book-open"),
        NavItem("circulation", "Issue / Return", "clipboard"),
        NavItem("reservations", "Book Reservations", "calendar"),
        NavItem("fines", "Library Fines", "credit-card"),
        NavItem("no-dues", "No-Dues Clearance", "check-circle"),
    ),
    "naac": (
        NavItem("overview", "Overview", "home"),
        NavItem("cycles", "Accreditation Cycles", "calendar"),
        NavItem("criteria", "Criteria & Metrics", "bar-chart"),
        NavItem("evidence", "Evidence Vault", "shield"),
        NavItem("reports", "IQAC Audit Reports", "file-text"),
    ),
    "non_teaching_staff": (
        NavItem("overview", "Overview", "home"),
        NavItem("tasks", "Assigned Tasks", "clipboard"),
        NavItem("transport", "Transport Operations", "bus"),
        NavItem("hostel", "Hostel Operations", "building"),
        NavItem("maintenance", "Maintenance Tickets", "settings"),
        NavItem("bookings", "Facility Bookings & Assets", "calendar"),
        NavItem("visitors", "Gate & Visitor Log", "users"),
        NavItem("reports", "Work Reports", "file-text"),
        NavItem("leaves", "Leave Requests", "clock"),
        NavItem("payslips", "My Payslips", "credit-card"),
    ),
    "parent": (
        NavItem("overview", "Overview", "home"),
        NavItem("ward-profile", "Ward Profile", "user"),
        NavItem("attendance", "Child Attendance", "check-circle"),
        NavItem("results", "Results & Progress", "bar-chart"),
        NavItem("fees", "Fee Status", "credit-card"),
        NavItem("transport", "Transport", "bus"),
        NavItem("hostel", "Hostel", "building"),
        NavItem("enquiries", "Enquiries & PTM", "message-square"),
    ),
    "principal": (
        NavItem("overview", "Overview", "home"),
        NavItem("approvals", "Executive Approvals", "check-circle"),
        NavItem("results", "Result Publication", "award"),
        NavItem("departments", "Departments Overview", "building"),
        NavItem("accreditation", "Accreditation Summary", "shield"),
        NavItem("admissions-placements", "Admissions & Placements", "briefcase"),
        NavItem("circulars", "Institutional Circulars", "bell"),
        NavItem("analytics", "Institutional Analytics", "bar-chart"),
    ),
    "super_admin": (
        NavItem("overview", "Overview", "home"),
        NavItem("institution", "Institution Profile", "building"),
        NavItem("departments", "Departments", "grid"),
        NavItem("staff", "Staff Accounts", "users"),
        NavItem("hr-ops", "HR Operations & Hiring", "briefcase"),
        NavItem("students", "Student Accounts", "graduation-cap"),
        NavItem("rbac", "Roles & Permissions", "shield"),
        NavItem("workflows", "Approval Workflows", "clipboard"),
        NavItem("governance", "Backups & API Keys", "settings"),
        NavItem("privacy", "DPDP Compliance", "shield"),
        NavItem("audit", "Audit Logs", "file-text"),
    ),
}

V1_MODULES: tuple[ModuleSpec, ...] = (
    ModuleSpec(
        "admission",
        "Admissions & Enrolment",
        "Module A",
        "Intake cycles, enquiries, applications, merit lists, and enrolment.",
        ("super_admin", "principal", "academic_admin"),
        ("Ref", "Applicant", "Programme", "Stage", "Updated"),
    ),
    ModuleSpec(
        "academic",
        "Academic Administration",
        "Module B",
        "Programmes, grading regulations, courses, offerings, and registrations.",
        ("super_admin", "principal", "academic_admin", "hod"),
        ("Code", "Title", "Credits", "Status", "Department"),
    ),
    ModuleSpec(
        "teaching",
        "Teaching & Learning",
        "Module C",
        "Classrooms, timetable slots, attendance sessions, assignments, quizzes.",
        ("super_admin", "academic_admin", "hod", "faculty"),
        ("Code", "Course", "Faculty", "Schedule", "Status"),
    ),
    ModuleSpec(
        "examination",
        "Examination & Results",
        "Module D",
        "Exam sessions, eligibility, hall tickets, marks, SGPA/CGPA, transcripts.",
        ("super_admin", "principal", "exam_controller", "hod"),
        ("Code", "Session", "Window", "Published", "Status"),
    ),
    ModuleSpec(
        "finance",
        "Finance & Accounts",
        "Module E",
        "Fee structures, invoices, payments, receipts, ledger, and budgets.",
        ("super_admin", "principal", "accountant"),
        ("Ref", "Account", "Amount", "Method", "Status"),
    ),
    ModuleSpec(
        "hr",
        "Human Resources",
        "Module F",
        "Employees, attendance, leave policies, payroll runs, and exit clearance.",
        ("super_admin", "principal", "accountant", "hod"),
        ("ID", "Employee", "Department", "Type", "Status"),
    ),
    ModuleSpec(
        "campus-ops",
        "Campus Operations",
        "Module G",
        "Facilities, maintenance, library loans, hostel, transport, and labs.",
        ("super_admin", "non_teaching_staff", "library", "academic_admin"),
        ("Ref", "Resource", "Unit", "Assigned", "Status"),
    ),
    ModuleSpec(
        "student-dev",
        "Student Development",
        "Module H",
        "Counselling, mentoring, grievances, surveys, and welfare aid.",
        ("super_admin", "principal", "hod", "faculty"),
        ("Ref", "Category", "Student", "Priority", "Status"),
    ),
    ModuleSpec(
        "placement",
        "Placements & Internships",
        "Module I",
        "Employers, CGPA-gated drives, applications, offers, and internships.",
        ("super_admin", "principal", "hod", "academic_admin"),
        ("Drive", "Company", "Role", "Package", "Status"),
    ),
    ModuleSpec(
        "research",
        "Research & Innovation",
        "Module J",
        "Sponsored grants, publications, patents, and PhD scholar milestones.",
        ("super_admin", "principal", "hod", "faculty", "naac"),
        ("Ref", "Title", "Lead", "Category", "Status"),
    ),
    ModuleSpec(
        "graduation",
        "Graduation & Convocation",
        "Module K",
        "Multi-department no-dues clearance, convocation, degree certificates.",
        ("super_admin", "principal", "exam_controller", "academic_admin"),
        ("Ref", "Student", "Programme", "Clearance", "Status"),
    ),
    ModuleSpec(
        "alumni",
        "Alumni Relations",
        "Module L",
        "Alumni directory, mentorships, events, and endowment donations.",
        ("super_admin", "principal", "academic_admin"),
        ("Ref", "Name", "Batch", "Company", "Status"),
    ),
    ModuleSpec(
        "accreditation",
        "Accreditation & IQAC",
        "Module M",
        "NAAC/NBA/IQAC/AISHE cycles, metrics, evidence, and audit reports.",
        ("super_admin", "principal", "naac", "hod"),
        ("Ref", "Cycle", "Criterion", "Owner", "Status"),
    ),
    ModuleSpec(
        "communication",
        "Communication Hub",
        "Module N",
        "Circulars, templates, multi-channel notifications, and delivery logs.",
        ("super_admin", "principal", "academic_admin", "hod"),
        ("Ref", "Title", "Channel", "Audience", "Status"),
    ),
    ModuleSpec(
        "system",
        "System & Governance",
        "Module O",
        "Institutions, RBAC, approval workflows, audit logs, API keys, backups.",
        ("super_admin",),
        ("Ref", "Resource", "Actor", "Action", "Status"),
    ),
)

V1_MODULES_BY_SLUG: dict[str, ModuleSpec] = {m.slug: m for m in V1_MODULES}


def dashboard_path_for_role(role: str | None) -> str:
    """Return the landing dashboard URL for a portal role."""
    if not role:
        return "/login"
    return ROLE_ROUTES.get(role, "/login")


def allowed_section_slugs(role: str) -> frozenset[str]:
    """Return the set of sidebar section slugs owned exclusively by `role`."""
    return frozenset(item.slug for item in ROLE_MENUS.get(role, ()))


def role_label(role: str) -> str:
    """Return human-readable label for a portal role."""
    return ROLE_LABELS.get(role, role.replace("_", " ").title())


def modules_for_role(role: str) -> tuple[ModuleSpec, ...]:
    """Return generic /api/v1 modules accessible to a given role."""
    return tuple(m for m in V1_MODULES if role in m.allowed_roles)
