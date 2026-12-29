"""Fixture data and validated actions for all 21 Student dashboard modules."""

from __future__ import annotations

from datetime import date
from typing import Any

from apps.web.providers.base import ActionResult
from apps.web.providers.fixtures.store import append_tenant_item, get_tenant_bucket

DEFAULT_CERTS = [
    {
        "id": "CRT-1001",
        "type": "Bonafide Certificate",
        "purpose": "Bank Education Loan",
        "date": "2026-10-12",
        "status": "Issued",
    },
    {
        "id": "CRT-1002",
        "type": "Conduct Certificate",
        "purpose": "Scholarship Renewal",
        "date": "2026-11-02",
        "status": "Pending",
    },
]

DEFAULT_LEAVES = [
    {
        "id": "LV-2001",
        "from_date": "2026-10-18",
        "to_date": "2026-10-19",
        "reason": "Family Function",
        "status": "Approved",
    },
    {
        "id": "LV-2002",
        "from_date": "2026-12-05",
        "to_date": "2026-12-06",
        "reason": "Medical Checkup",
        "status": "Pending",
    },
]

DEFAULT_REQUESTS = [
    {
        "id": "REQ-3001",
        "category": "Academic",
        "description": "Lab seat swap request for CS302",
        "date": "2026-11-18",
        "status": "In Review",
    },
]


def get_student_section(
    *,
    tenant_id: str,
    user_id: str,
    section: str,
    subtab: str = "",
) -> dict[str, Any]:
    """Return view-model dict for any of the 21 Student dashboard modules."""
    sec = section or "overview"

    if sec == "overview":
        return {
            "page_title": "Student Dashboard",
            "subtitle": "B.Tech CSE · Semester V · Section A · Roll No. 24CSE042",
            "kpis": [
                {"label": "Overall Attendance", "value": "88.4%", "sub": "Target minimum: 75%"},
                {"label": "Current CGPA", "value": "8.62", "sub": "SGPA Sem IV: 8.75"},
                {"label": "Pending Fees", "value": "₹0", "sub": "Semester V cleared"},
                {"label": "Active Assignments", "value": "3", "sub": "1 due within 48 hours"},
            ],
            "sections": [
                {
                    "title": "Upcoming Schedule Today",
                    "columns": ["Time", "Course", "Faculty", "Room", "Status"],
                    "rows": [
                        [
                            "09:00-10:00",
                            "CS301 Database Systems",
                            "Dr. Priya Nair",
                            "CS-201",
                            "Scheduled",
                        ],
                        [
                            "10:15-11:15",
                            "CS302 Operating Systems",
                            "Dr. Arjun Menon",
                            "CS-204",
                            "Scheduled",
                        ],
                        [
                            "11:30-12:30",
                            "CS303 Computer Networks",
                            "Prof. Sneha Iyer",
                            "CS-102",
                            "Scheduled",
                        ],
                        ["14:00-16:00", "CS305 DBMS Lab", "Dr. Priya Nair", "Lab-3", "Lab"],
                    ],
                },
                {
                    "title": "Recent Notifications",
                    "columns": ["Date", "Title", "Category"],
                    "rows": [
                        ["2026-12-27", "Semester V Hall Tickets Released", "Examination"],
                        ["2026-12-24", "Library Book Due Reminder: OS Concepts", "Library"],
                        ["2026-12-20", "Placement Pre-Talk: Infosys Springboard", "Placement"],
                    ],
                },
            ],
        }

    if sec == "profile":
        return {
            "page_title": "My Profile",
            "subtitle": "Read-only institutional identity and guardian record.",
            "custom_cards": [
                {
                    "title": "Academic Identity",
                    "items": [
                        {"label": "Student ID", "value": user_id},
                        {"label": "Roll Number", "value": "24CSE042"},
                        {"label": "Programme", "value": "B.Tech Computer Science & Engineering"},
                        {"label": "Batch / Semester", "value": "2024-2028 · Semester V (Sec A)"},
                        {"label": "Advisor", "value": "Dr. Priya Nair"},
                    ],
                },
                {
                    "title": "Personal & Guardian",
                    "items": [
                        {"label": "Full Name", "value": "Aarav Sharma"},
                        {"label": "Email", "value": "student@cms.edu"},
                        {"label": "Guardian", "value": "Ramesh Sharma"},
                        {"label": "Emergency Contact", "value": "+91-98XXXXXX10"},
                        {"label": "Blood Group", "value": "O+"},
                    ],
                },
            ],
        }

    if sec == "academics":
        return {
            "page_title": "Academic Management",
            "subtitle": "Enrolled courses, credits, and curriculum progress.",
            "kpis": [
                {"label": "Registered Credits", "value": "22", "sub": "Semester V"},
                {"label": "Completed Credits", "value": "88 / 160", "sub": "55% degree progress"},
            ],
            "sections": [
                {
                    "title": "Enrolled Courses",
                    "columns": ["Code", "Course Title", "Type", "Credits", "Faculty"],
                    "rows": [
                        ["CS301", "Database Management Systems", "Theory", "4", "Dr. Priya Nair"],
                        ["CS302", "Operating Systems", "Theory", "4", "Dr. Arjun Menon"],
                        ["CS303", "Computer Networks", "Theory", "3", "Prof. Sneha Iyer"],
                        [
                            "CS304",
                            "Design & Analysis of Algorithms",
                            "Theory",
                            "4",
                            "Dr. Kavita Rao",
                        ],
                        ["CS305", "DBMS Laboratory", "Laboratory", "2", "Dr. Priya Nair"],
                        ["HS301", "Engineering Economics", "Elective", "3", "Prof. Ravi Verma"],
                    ],
                }
            ],
        }

    if sec == "materials":
        return {
            "page_title": "Study Materials & Quizzes",
            "subtitle": "Lecture notes, slide decks, and practice quizzes.",
            "sections": [
                {
                    "title": "Course Materials",
                    "columns": ["Course", "Title", "Format", "Uploaded", "Status"],
                    "rows": [
                        ["CS301", "Normalization & BCNF Slides", "PDF", "2026-12-10", "Available"],
                        ["CS302", "CPU Scheduling Algorithms", "PDF", "2026-12-12", "Available"],
                        [
                            "CS303",
                            "TCP/IP Congestion Control Notes",
                            "PDF",
                            "2026-12-15",
                            "Available",
                        ],
                    ],
                },
                {
                    "title": "Online Quizzes",
                    "columns": ["Course", "Quiz", "Duration", "Due", "Score"],
                    "rows": [
                        ["CS301", "SQL Joins & Indexing", "20 min", "2026-12-22", "18 / 20"],
                        ["CS302", "Deadlocks Quick Check", "15 min", "2026-12-30", "Pending"],
                    ],
                },
            ],
        }

    if sec == "attendance":
        return {
            "page_title": "Attendance Management",
            "subtitle": "Subject-wise attendance tracking and target calculator.",
            "kpis": [
                {"label": "Overall", "value": "88.4%", "sub": "152 / 172 classes"},
                {"label": "Below 75%", "value": "0", "sub": "All subjects eligible"},
            ],
            "attendance_calc": {"attended": 152, "total": 172},
            "sections": [
                {
                    "title": "Subject-wise Attendance",
                    "columns": ["Code", "Course", "Attended", "Total", "Percentage", "Status"],
                    "rows": [
                        ["CS301", "Database Systems", "34", "38", "89.5%", "Safe"],
                        ["CS302", "Operating Systems", "32", "36", "88.9%", "Safe"],
                        ["CS303", "Computer Networks", "28", "34", "82.4%", "Safe"],
                        ["CS304", "Algorithms", "36", "40", "90.0%", "Safe"],
                        ["CS305", "DBMS Lab", "22", "24", "91.7%", "Safe"],
                    ],
                }
            ],
        }

    if sec == "timetable":
        return {
            "page_title": "Timetable",
            "subtitle": "Weekly class schedule for Semester V · Section A.",
            "sections": [
                {
                    "title": "Weekly Grid",
                    "columns": ["Day", "09:00-10:00", "10:15-11:15", "11:30-12:30", "14:00-16:00"],
                    "rows": [
                        [
                            "Monday",
                            "CS301 (201)",
                            "CS302 (204)",
                            "CS303 (102)",
                            "CS305 Lab (Lab-3)",
                        ],
                        ["Tuesday", "CS304 (201)", "CS301 (201)", "HS301 (105)", "Free / Library"],
                        ["Wednesday", "CS302 (204)", "CS303 (102)", "CS304 (201)", "Mini Project"],
                        ["Thursday", "CS301 (201)", "CS304 (201)", "CS302 (204)", "Mentoring Hour"],
                        ["Friday", "CS303 (102)", "HS301 (105)", "CS304 (201)", "Placement Prep"],
                    ],
                }
            ],
        }

    if sec == "assignments":
        return {
            "page_title": "Assignments and Submissions",
            "subtitle": "Track deadlines, submission status, and faculty feedback.",
            "sections": [
                {
                    "title": "Course Assignments",
                    "columns": ["Code", "Title", "Due Date", "Max Marks", "Status", "Score"],
                    "rows": [
                        [
                            "CS301",
                            "ER Diagram & Schema Design",
                            "2026-12-20",
                            "20",
                            "Evaluated",
                            "18 / 20",
                        ],
                        [
                            "CS302",
                            "Process Scheduler Simulation",
                            "2026-12-31",
                            "25",
                            "Pending",
                            "—",
                        ],
                        [
                            "CS303",
                            "Subnetting Problem Set",
                            "2027-01-04",
                            "15",
                            "Submitted",
                            "Awaiting grade",
                        ],
                    ],
                }
            ],
        }

    if sec == "exams":
        tab = subtab or "eligibility"
        subtabs = [
            {"slug": "eligibility", "label": "Eligibility"},
            {"slug": "hall-tickets", "label": "Hall Tickets"},
            {"slug": "requests", "label": "Exam Requests"},
        ]
        if tab == "hall-tickets":
            table = {
                "title": "Hall Tickets",
                "columns": ["Session", "Seat", "Room", "Released", "Status"],
                "rows": [
                    ["Dec 2026 Regular", "A-14", "Hall-B2", "2026-12-27", "Available"],
                ],
            }
        elif tab == "requests":
            table = {
                "title": "Revaluation & Exam Requests",
                "columns": ["Ref", "Course", "Request Type", "Submitted", "Status"],
                "rows": [
                    ["EXR-102", "CS204 Discrete Math", "Photocopy", "2026-06-12", "Completed"],
                ],
            }
        else:
            table = {
                "title": "Exam Eligibility",
                "columns": ["Code", "Course", "Attendance", "Fee Status", "Eligibility"],
                "rows": [
                    ["CS301", "Database Systems", "89.5%", "Cleared", "Eligible"],
                    ["CS302", "Operating Systems", "88.9%", "Cleared", "Eligible"],
                    ["CS303", "Computer Networks", "82.4%", "Cleared", "Eligible"],
                    ["CS304", "Algorithms", "90.0%", "Cleared", "Eligible"],
                ],
            }
        return {
            "page_title": "Examination Management",
            "subtitle": "Eligibility status, hall tickets, and exam service requests.",
            "subtabs": subtabs,
            "active_subtab": tab,
            "sections": [table],
        }

    if sec == "results":
        return {
            "page_title": "Results and Marks",
            "subtitle": "Semester grades, SGPA, and cumulative CGPA.",
            "kpis": [
                {"label": "CGPA", "value": "8.62", "sub": "Up to Semester IV"},
                {"label": "Last SGPA", "value": "8.75", "sub": "Semester IV"},
                {"label": "Backlogs", "value": "0", "sub": "All cleared"},
            ],
            "sections": [
                {
                    "title": "Semester Summary",
                    "columns": ["Semester", "Credits", "SGPA", "Result", "Published"],
                    "rows": [
                        ["Semester I", "20", "8.40", "PASS", "2025-01-20"],
                        ["Semester II", "22", "8.55", "PASS", "2025-06-22"],
                        ["Semester III", "22", "8.78", "PASS", "2026-01-18"],
                        ["Semester IV", "24", "8.75", "PASS", "2026-06-25"],
                    ],
                }
            ],
        }

    if sec == "fees":
        return {
            "page_title": "Fees and Payments",
            "subtitle": "Fee ledger, invoices, and payment receipts.",
            "kpis": [
                {
                    "label": "Total Billed (Sem V)",
                    "value": "₹65,000",
                    "sub": "Tuition + Exam + Lab",
                },
                {"label": "Paid", "value": "₹65,000", "sub": "Receipt #RCP-2026-441"},
                {"label": "Outstanding", "value": "₹0", "sub": "No dues pending"},
            ],
            "sections": [
                {
                    "title": "Payment History",
                    "columns": ["Receipt", "Term", "Amount", "Method", "Date", "Status"],
                    "rows": [
                        [
                            "RCP-2026-441",
                            "Sem V Tuition",
                            "₹60,000",
                            "UPI",
                            "2026-08-10",
                            "Verified",
                        ],
                        [
                            "RCP-2026-512",
                            "Sem V Exam Fee",
                            "₹5,000",
                            "NetBanking",
                            "2026-11-12",
                            "Verified",
                        ],
                    ],
                }
            ],
        }

    if sec == "placements":
        return {
            "page_title": "Placements & Internships",
            "subtitle": "Eligible campus drives, applications, and internship records.",
            "sections": [
                {
                    "title": "Upcoming Campus Drives",
                    "columns": ["Company", "Role", "Min CGPA", "Package", "Drive Date", "Status"],
                    "rows": [
                        [
                            "Infosys",
                            "Systems Engineer",
                            "6.5",
                            "₹4.5 LPA",
                            "2027-01-18",
                            "Eligible",
                        ],
                        [
                            "TCS Digital",
                            "Software Developer",
                            "7.5",
                            "₹7.0 LPA",
                            "2027-01-25",
                            "Applied",
                        ],
                    ],
                }
            ],
        }

    if sec == "welfare":
        return {
            "page_title": "Student Welfare & Grievances",
            "subtitle": "Mentoring, counselling support, and grievance redressal.",
            "sections": [
                {
                    "title": "Mentoring Sessions",
                    "columns": ["Date", "Mentor", "Topic", "Status"],
                    "rows": [
                        ["2026-11-05", "Dr. Priya Nair", "Semester V Academic Review", "Completed"],
                        ["2027-01-10", "Dr. Priya Nair", "Internship Readiness", "Scheduled"],
                    ],
                }
            ],
        }

    if sec == "graduation":
        return {
            "page_title": "Graduation & Alumni",
            "subtitle": "Clearance status and alumni network preview.",
            "sections": [
                {
                    "title": "No-Dues Readiness",
                    "columns": ["Department", "Status", "Remarks"],
                    "rows": [
                        ["Accounts", "Cleared", "Zero pending balance"],
                        ["Library", "Pending Return", "1 book currently issued"],
                        ["Hostel", "N/A", "Day scholar / Active"],
                    ],
                }
            ],
        }

    if sec == "transport":
        return {
            "page_title": "Transport Management",
            "subtitle": "Bus route assignment and pass validity.",
            "sections": [
                {
                    "title": "Active Bus Pass",
                    "columns": ["Route", "Stop", "Pickup Time", "Bus No.", "Valid Till", "Status"],
                    "rows": [
                        [
                            "Route R-04",
                            "Central Park Gate",
                            "07:45 AM",
                            "KA-01-F-4021",
                            "2027-05-31",
                            "Active",
                        ],
                    ],
                }
            ],
        }

    if sec == "hostel":
        return {
            "page_title": "Hostel Management",
            "subtitle": "Room allocation, mess plan, and gate-pass history.",
            "sections": [
                {
                    "title": "Room Allocation",
                    "columns": ["Block", "Room", "Sharing", "Warden", "Status"],
                    "rows": [
                        ["Block B", "B-214", "Double", "Mr. Rajesh Kulkarni", "Allocated"],
                    ],
                }
            ],
        }

    if sec == "library":
        tab = subtab or "issued"
        subtabs = [
            {"slug": "catalogue", "label": "Catalogue"},
            {"slug": "issued", "label": "Issued Books"},
            {"slug": "reservations", "label": "Reservations"},
            {"slug": "digital", "label": "Digital Resources"},
            {"slug": "history-fines", "label": "History & Fines"},
            {"slug": "no-dues", "label": "No-Dues"},
        ]
        tab_map = {
            "catalogue": {
                "title": "Library Catalogue",
                "columns": ["ISBN", "Title", "Author", "Copies", "Shelf"],
                "rows": [
                    ["978-0133594140", "Operating System Concepts", "Silberschatz", "4", "CS-B2"],
                    ["978-0078022159", "Database System Concepts", "Korth", "6", "CS-A1"],
                ],
            },
            "issued": {
                "title": "Currently Issued Books",
                "columns": ["Book ID", "Title", "Issued On", "Due Date", "Fine"],
                "rows": [
                    ["BK-2041", "Operating System Concepts", "2026-12-10", "2026-12-31", "₹0"],
                ],
            },
            "reservations": {
                "title": "Active Reservations",
                "columns": ["Ref", "Title", "Requested", "Queue Pos", "Status"],
                "rows": [
                    ["RSV-44", "Computer Networks (Tanenbaum)", "2026-12-20", "1", "Waiting"],
                ],
            },
            "digital": {
                "title": "Digital Library & E-Journals",
                "columns": ["Resource", "Provider", "Access"],
                "rows": [
                    ["IEEE Xplore", "Institutional License", "Active"],
                    ["ACM Digital Library", "Institutional License", "Active"],
                ],
            },
            "history-fines": {
                "title": "Borrowing History & Fines",
                "columns": ["Title", "Returned On", "Fine", "Status"],
                "rows": [
                    ["Introduction to Algorithms", "2026-11-28", "₹0", "Returned"],
                ],
            },
            "no-dues": {
                "title": "Library No-Dues Status",
                "columns": ["Check", "Result", "Notes"],
                "rows": [
                    ["Pending Books", "1 Book Out", "Return BK-2041 before semester end"],
                    ["Pending Fines", "₹0", "No fines due"],
                ],
            },
        }
        return {
            "page_title": "Library Management",
            "subtitle": "Catalogue search, issued books, reservations, and no-dues.",
            "subtabs": subtabs,
            "active_subtab": tab,
            "sections": [tab_map.get(tab, tab_map["issued"])],
        }

    if sec == "certificates":
        certs = get_tenant_bucket(tenant_id, "student_certs", DEFAULT_CERTS)
        return {
            "page_title": "Certificates and Documents",
            "subtitle": "Request official institutional certificates and track status.",
            "sections": [
                {
                    "title": "My Certificate Requests",
                    "columns": ["Ref", "Type", "Purpose", "Requested", "Status"],
                    "rows": [
                        [c["id"], c["type"], c["purpose"], c["date"], c["status"]] for c in certs
                    ],
                }
            ],
            "forms": [
                {
                    "title": "Request Certificate",
                    "action": "stu-cert",
                    "action_url": "/student?section=certificates",
                    "submit_label": "Submit Request",
                    "fields": [
                        {
                            "name": "type",
                            "label": "Certificate Type",
                            "type": "select",
                            "required": True,
                            "options": [
                                "Bonafide Certificate",
                                "Conduct Certificate",
                                "Transfer Certificate",
                            ],
                        },
                        {
                            "name": "purpose",
                            "label": "Purpose",
                            "type": "text",
                            "required": True,
                            "placeholder": "e.g., Passport verification",
                        },
                    ],
                }
            ],
        }

    if sec == "leaves":
        leaves = get_tenant_bucket(tenant_id, "student_leaves", DEFAULT_LEAVES)
        return {
            "page_title": "Leave Management",
            "subtitle": "Apply for academic leave and monitor approval status.",
            "sections": [
                {
                    "title": "Leave Applications",
                    "columns": ["Ref", "From", "To", "Reason", "Status"],
                    "rows": [
                        [lv["id"], lv["from_date"], lv["to_date"], lv["reason"], lv["status"]]
                        for lv in leaves
                    ],
                }
            ],
            "forms": [
                {
                    "title": "Apply for Leave",
                    "action": "stu-leave",
                    "action_url": "/student?section=leaves",
                    "submit_label": "Submit Leave Request",
                    "fields": [
                        {
                            "name": "from_date",
                            "label": "From Date",
                            "type": "date",
                            "required": True,
                        },
                        {"name": "to_date", "label": "To Date", "type": "date", "required": True},
                        {
                            "name": "reason",
                            "label": "Reason",
                            "type": "textarea",
                            "required": True,
                            "placeholder": "Brief reason for leave",
                        },
                    ],
                }
            ],
        }

    if sec == "requests":
        reqs = get_tenant_bucket(tenant_id, "student_requests", DEFAULT_REQUESTS)
        return {
            "page_title": "Requests and Complaints",
            "subtitle": "Submit service requests or complaints to campus departments.",
            "sections": [
                {
                    "title": "Submitted Requests",
                    "columns": ["Ref", "Category", "Description", "Date", "Status"],
                    "rows": [
                        [r["id"], r["category"], r["description"], r["date"], r["status"]]
                        for r in reqs
                    ],
                }
            ],
            "forms": [
                {
                    "title": "Submit Request / Complaint",
                    "action": "stu-req",
                    "action_url": "/student?section=requests",
                    "submit_label": "Submit Request",
                    "fields": [
                        {
                            "name": "category",
                            "label": "Category",
                            "type": "select",
                            "required": True,
                            "options": [
                                "Academic",
                                "Examination",
                                "Fees",
                                "Hostel",
                                "Transport",
                                "Library",
                                "General",
                            ],
                        },
                        {
                            "name": "description",
                            "label": "Description",
                            "type": "textarea",
                            "required": True,
                            "placeholder": "Describe your request clearly",
                        },
                    ],
                }
            ],
        }

    if sec == "notifications":
        return {
            "page_title": "Notifications",
            "subtitle": "Official circulars, reminders, and academic alerts.",
            "sections": [
                {
                    "title": "Inbox",
                    "columns": ["Date", "Channel", "Subject", "Status"],
                    "rows": [
                        ["2026-12-27", "In-App", "Semester V Hall Tickets Released", "Unread"],
                        ["2026-12-24", "Email", "Library Book Due Reminder", "Read"],
                        ["2026-12-20", "In-App", "Placement Pre-Talk: Infosys", "Read"],
                    ],
                }
            ],
        }

    if sec == "settings":
        return {
            "page_title": "Settings",
            "subtitle": "Notification preferences and security controls.",
            "custom_cards": [
                {
                    "title": "Account Security",
                    "items": [
                        {"label": "Session Auth", "value": "HttpOnly Signed Cookie"},
                        {"label": "MFA Status", "value": "Configured in Phase 6"},
                        {"label": "Password Reset", "value": "Available via /password-reset"},
                    ],
                },
                {
                    "title": "Communication Preferences",
                    "items": [
                        {"label": "Email Alerts", "value": "Enabled"},
                        {"label": "SMS Alerts", "value": "Enabled"},
                        {"label": "WhatsApp Circulars", "value": "Opt-in"},
                    ],
                },
            ],
        }

    return {
        "page_title": "Student Portal",
        "subtitle": "Select a module from the sidebar.",
        "sections": [],
    }


def perform_student_action(
    *,
    tenant_id: str,
    action: str,
    payload: dict[str, Any],
) -> ActionResult:
    """Validate and execute Student dashboard fixture actions."""
    today_iso = date.today().isoformat()

    if action == "stu-cert":
        cert_type = str(payload.get("type") or "").strip()
        purpose = str(payload.get("purpose") or "").strip()
        if cert_type not in {"Bonafide Certificate", "Conduct Certificate", "Transfer Certificate"}:
            return ActionResult(
                False, "Invalid certificate type.", {"type": "Choose a valid certificate type."}
            )
        if len(purpose) < 3:
            return ActionResult(
                False,
                "Purpose must be at least 3 characters.",
                {"purpose": "Enter a brief purpose."},
            )
        rec = append_tenant_item(
            tenant_id,
            "student_certs",
            {"type": cert_type, "purpose": purpose, "date": today_iso, "status": "Pending"},
            DEFAULT_CERTS,
        )
        return ActionResult(
            True, f"Certificate request {rec['id']} submitted.", record_id=rec["id"]
        )

    if action == "stu-leave":
        from_date = str(payload.get("from_date") or "").strip()
        to_date = str(payload.get("to_date") or "").strip()
        reason = str(payload.get("reason") or "").strip()
        if not from_date or not to_date:
            return ActionResult(False, "Both start and end dates are required.")
        if to_date < from_date:
            return ActionResult(False, "End date cannot be earlier than start date.")
        if len(reason) < 3:
            return ActionResult(False, "Please provide a reason for your leave.")
        rec = append_tenant_item(
            tenant_id,
            "student_leaves",
            {"from_date": from_date, "to_date": to_date, "reason": reason, "status": "Pending"},
            DEFAULT_LEAVES,
        )
        return ActionResult(
            True, f"Leave request {rec['id']} submitted for approval.", record_id=rec["id"]
        )

    if action == "stu-req":
        category = str(payload.get("category") or "").strip()
        description = str(payload.get("description") or "").strip()
        allowed = {"Academic", "Examination", "Fees", "Hostel", "Transport", "Library", "General"}
        if category not in allowed:
            return ActionResult(False, "Invalid request category.")
        if len(description) < 5:
            return ActionResult(False, "Description must be at least 5 characters.")
        rec = append_tenant_item(
            tenant_id,
            "student_requests",
            {
                "category": category,
                "description": description,
                "date": today_iso,
                "status": "Submitted",
            },
            DEFAULT_REQUESTS,
        )
        return ActionResult(
            True, f"Request {rec['id']} submitted successfully.", record_id=rec["id"]
        )

    return ActionResult(False, f"Unknown student action: {action}")
