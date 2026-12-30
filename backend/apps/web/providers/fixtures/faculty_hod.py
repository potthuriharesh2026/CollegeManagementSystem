"""Complete fixture data and validated actions for Faculty and HOD dashboards."""

from __future__ import annotations

from datetime import date
from typing import Any

from apps.web.providers.base import ActionResult
from apps.web.providers.fixtures.store import (
    append_tenant_item,
    get_tenant_bucket,
    update_tenant_item,
)

DEFAULT_FAC_NAAC = [
    {
        "id": "NEV-401",
        "cycle_id": "NAAC-C3",
        "criterion": "Criterion II",
        "title": "Outcome Attainment Sheet CS301",
        "status": "Submitted",
    },
]

DEFAULT_FAC_EVALS = [
    {
        "id": "EVL-101",
        "submission_id": "SUB-881",
        "marks": "18",
        "grade": "A",
        "status": "Evaluated",
        "feedback": "Well-normalized schema.",
    },
]

DEFAULT_FAC_MATERIALS = [
    {
        "id": "MAT-201",
        "course": "CS301",
        "title": "Normalization & BCNF Slides",
        "kind": "PDF",
        "uploaded": "2026-12-10",
    },
    {
        "id": "MAT-202",
        "course": "CS305",
        "title": "SQL Indexing Lab Manual",
        "kind": "PDF",
        "uploaded": "2026-12-14",
    },
]

DEFAULT_FAC_MARKS = [
    {
        "id": "MRK-301",
        "student_id": "24CSE042",
        "course": "CS301",
        "assessment": "IA-1",
        "marks": "26 / 30",
        "status": "Saved",
    },
    {
        "id": "MRK-302",
        "student_id": "24CSE011",
        "course": "CS301",
        "assessment": "IA-1",
        "marks": "24 / 30",
        "status": "Saved",
    },
]

DEFAULT_FAC_RESEARCH = [
    {
        "id": "RES-101",
        "title": "Adaptive Sharding in Distributed DBMS",
        "kind": "Journal",
        "venue": "IEEE Access",
        "year": "2026",
        "status": "Published",
    },
]

DEFAULT_FAC_LEAVES = [
    {
        "id": "FLV-101",
        "from_date": "2026-12-27",
        "to_date": "2026-12-28",
        "type": "Casual",
        "reason": "Conference travel",
        "status": "Pending",
    },
]

DEFAULT_HOD_NOTICES = [
    {
        "id": "NTC-501",
        "title": "Internal Assessment Review Meeting",
        "audience": "Faculty",
        "date": "2026-12-26",
        "status": "Published",
    },
]

DEFAULT_HOD_APPROVALS = [
    {
        "id": "APV-112",
        "kind": "Faculty Leave",
        "submitted_by": "Dr. Priya Nair",
        "date": "2026-12-27",
        "status": "Pending",
    },
    {
        "id": "APV-113",
        "kind": "Attendance Correction",
        "submitted_by": "Dr. Arjun Menon",
        "date": "2026-12-28",
        "status": "Pending",
    },
]


def get_faculty_section(*, tenant_id: str, section: str) -> dict[str, Any]:
    """Return complete view-model dict for every Faculty sidebar module."""
    sec = section or "overview"

    if sec == "profile":
        return {
            "page_title": "My Profile",
            "subtitle": "Faculty appointment, department, and contact record.",
            "custom_cards": [
                {
                    "title": "Faculty Identity",
                    "items": [
                        {"label": "Employee ID", "value": "EMP-CSE-014"},
                        {"label": "Name", "value": "Dr. Priya Nair"},
                        {"label": "Designation", "value": "Associate Professor"},
                        {"label": "Department", "value": "Computer Science & Engineering"},
                        {"label": "Joining Date", "value": "2019-07-01"},
                    ],
                },
                {
                    "title": "Academic Specialization",
                    "items": [
                        {"label": "Qualification", "value": "Ph.D. (Computer Science)"},
                        {"label": "Research Area", "value": "Distributed Databases"},
                        {"label": "Official Email", "value": "faculty@cms.edu"},
                        {"label": "Office Cabin", "value": "CS-Block Room 308"},
                    ],
                },
            ],
        }

    if sec == "subjects":
        return {
            "page_title": "Assigned Subjects",
            "subtitle": "Courses assigned for Academic Session 2026-2027.",
            "sections": [
                {
                    "title": "Teaching Load",
                    "columns": ["Code", "Title", "Semester", "Section", "Hours/Week"],
                    "rows": [
                        ["CS301", "Database Management Systems", "V", "A", "4"],
                        ["CS305", "DBMS Laboratory", "V", "A", "3"],
                        ["CS412", "Distributed Databases", "VII", "A", "3"],
                    ],
                }
            ],
        }

    if sec == "timetable":
        return {
            "page_title": "Faculty Timetable",
            "subtitle": "Weekly teaching schedule across assigned sections.",
            "sections": [
                {
                    "title": "Weekly Grid",
                    "columns": ["Day", "09:00-10:00", "10:15-11:15", "11:30-12:30", "14:00-16:00"],
                    "rows": [
                        ["Monday", "CS301 (V-A)", "Free", "CS412 (VII-A)", "CS305 Lab (Lab-3)"],
                        ["Tuesday", "Free", "CS301 (V-A)", "Free", "Research / Mentoring"],
                        ["Wednesday", "CS412 (VII-A)", "Free", "CS301 (V-A)", "Lab Prep"],
                        ["Thursday", "CS301 (V-A)", "Free", "CS412 (VII-A)", "Student Advising"],
                        ["Friday", "Free", "CS305 Review", "Free", "Department Meeting"],
                    ],
                }
            ],
        }

    if sec == "attendance":
        return {
            "page_title": "Mark Attendance",
            "subtitle": "Record period-wise class attendance (locked after 48 hours).",
            "sections": [
                {
                    "title": "Today's Sessions",
                    "columns": ["Period", "Course", "Section", "Room", "Status"],
                    "rows": [
                        ["09:00-10:00", "CS301 Database Systems", "V-A", "CS-201", "Marked"],
                        ["14:00-16:00", "CS305 DBMS Lab", "V-A", "Lab-3", "Pending"],
                    ],
                }
            ],
            "forms": [
                {
                    "title": "Quick Attendance Entry",
                    "action": "fac-attendance",
                    "action_url": "/faculty?section=attendance",
                    "submit_label": "Save Attendance",
                    "fields": [
                        {
                            "name": "course",
                            "label": "Course",
                            "type": "select",
                            "required": True,
                            "options": ["CS301", "CS305", "CS412"],
                        },
                        {
                            "name": "period",
                            "label": "Period",
                            "type": "select",
                            "required": True,
                            "options": ["09:00-10:00", "10:15-11:15", "14:00-16:00"],
                        },
                        {
                            "name": "present_count",
                            "label": "Students Present",
                            "type": "number",
                            "required": True,
                            "default": "54",
                        },
                    ],
                }
            ],
        }

    if sec == "assignments":
        evals = get_tenant_bucket(tenant_id, "faculty_evals", DEFAULT_FAC_EVALS)
        return {
            "page_title": "Assignments & Evaluation",
            "subtitle": "Evaluate student submissions and publish marks/feedback.",
            "sections": [
                {
                    "title": "Recent Evaluations",
                    "columns": ["Ref", "Submission ID", "Marks", "Grade", "Status", "Feedback"],
                    "rows": [
                        [
                            e["id"],
                            e["submission_id"],
                            e["marks"],
                            e["grade"],
                            e["status"],
                            e["feedback"],
                        ]
                        for e in evals
                    ],
                }
            ],
            "forms": [
                {
                    "title": "Evaluate Submission",
                    "action": "fac-eval",
                    "action_url": "/faculty?section=assignments",
                    "submit_label": "Save Evaluation",
                    "fields": [
                        {
                            "name": "submission_id",
                            "label": "Submission ID",
                            "type": "text",
                            "required": True,
                            "default": "SUB-882",
                        },
                        {
                            "name": "marks",
                            "label": "Marks (0-100)",
                            "type": "number",
                            "required": True,
                            "default": "85",
                        },
                        {
                            "name": "grade",
                            "label": "Grade",
                            "type": "select",
                            "required": True,
                            "options": ["O", "A+", "A", "B+", "B", "C"],
                        },
                        {
                            "name": "status",
                            "label": "Evaluation Status",
                            "type": "select",
                            "required": True,
                            "options": ["Evaluated", "Resubmission Required"],
                        },
                        {
                            "name": "feedback",
                            "label": "Feedback",
                            "type": "textarea",
                            "required": False,
                        },
                    ],
                }
            ],
        }

    if sec == "materials":
        mats = get_tenant_bucket(tenant_id, "faculty_materials", DEFAULT_FAC_MATERIALS)
        return {
            "page_title": "Study Materials & Quizzes",
            "subtitle": "Publish lecture notes, lab manuals, and quizzes for students.",
            "sections": [
                {
                    "title": "Published Materials",
                    "columns": ["Ref", "Course", "Title", "Format", "Uploaded"],
                    "rows": [
                        [m["id"], m["course"], m["title"], m["kind"], m["uploaded"]] for m in mats
                    ],
                }
            ],
            "forms": [
                {
                    "title": "Add Study Material",
                    "action": "fac-material",
                    "action_url": "/faculty?section=materials",
                    "submit_label": "Publish Material",
                    "fields": [
                        {
                            "name": "course",
                            "label": "Course",
                            "type": "select",
                            "required": True,
                            "options": ["CS301", "CS305", "CS412"],
                        },
                        {
                            "name": "title",
                            "label": "Material Title",
                            "type": "text",
                            "required": True,
                        },
                        {
                            "name": "kind",
                            "label": "Format",
                            "type": "select",
                            "required": True,
                            "options": ["PDF", "Slides", "Quiz", "Video Link"],
                        },
                    ],
                }
            ],
        }

    if sec == "marks":
        marks = get_tenant_bucket(tenant_id, "faculty_marks", DEFAULT_FAC_MARKS)
        return {
            "page_title": "Internal Marks",
            "subtitle": "Enter and lock internal assessment marks for assigned courses.",
            "sections": [
                {
                    "title": "Saved Marks",
                    "columns": ["Ref", "Student", "Course", "Assessment", "Marks", "Status"],
                    "rows": [
                        [
                            m["id"],
                            m["student_id"],
                            m["course"],
                            m["assessment"],
                            m["marks"],
                            m["status"],
                        ]
                        for m in marks
                    ],
                }
            ],
            "forms": [
                {
                    "title": "Enter Internal Marks",
                    "action": "fac-marks",
                    "action_url": "/faculty?section=marks",
                    "submit_label": "Save Marks",
                    "fields": [
                        {
                            "name": "student_id",
                            "label": "Roll Number",
                            "type": "text",
                            "required": True,
                            "default": "24CSE042",
                        },
                        {
                            "name": "course",
                            "label": "Course",
                            "type": "select",
                            "required": True,
                            "options": ["CS301", "CS305", "CS412"],
                        },
                        {
                            "name": "assessment",
                            "label": "Assessment",
                            "type": "select",
                            "required": True,
                            "options": ["IA-1", "IA-2", "Lab Internal"],
                        },
                        {
                            "name": "marks",
                            "label": "Marks (out of 30)",
                            "type": "number",
                            "required": True,
                        },
                    ],
                }
            ],
        }

    if sec == "mentoring":
        return {
            "page_title": "Mentoring & Counselling",
            "subtitle": "Student mentees, advising sessions, and academic action items.",
            "sections": [
                {
                    "title": "Assigned Mentees",
                    "columns": ["Roll #", "Student", "Semester", "Last Meeting", "Action Items"],
                    "rows": [
                        [
                            "24CSE042",
                            "Aarav Sharma",
                            "Sem 5",
                            "2026-12-20",
                            "Prepare OS lab mini-project",
                        ],
                        [
                            "24CSE045",
                            "Meera Nair",
                            "Sem 5",
                            "2026-12-22",
                            "Continue research seminar prep",
                        ],
                    ],
                }
            ],
        }

    if sec == "research":
        items = get_tenant_bucket(tenant_id, "faculty_research", DEFAULT_FAC_RESEARCH)
        return {
            "page_title": "Research & Publications",
            "subtitle": "Track journals, conferences, patents, and sponsored grants.",
            "sections": [
                {
                    "title": "Publications & Patents",
                    "columns": ["Ref", "Title", "Type", "Venue", "Year", "Status"],
                    "rows": [
                        [r["id"], r["title"], r["kind"], r["venue"], r["year"], r["status"]]
                        for r in items
                    ],
                }
            ],
            "forms": [
                {
                    "title": "Add Research Record",
                    "action": "fac-research",
                    "action_url": "/faculty?section=research",
                    "submit_label": "Save Record",
                    "fields": [
                        {"name": "title", "label": "Title", "type": "text", "required": True},
                        {
                            "name": "kind",
                            "label": "Type",
                            "type": "select",
                            "required": True,
                            "options": ["Journal", "Conference", "Patent", "Grant"],
                        },
                        {
                            "name": "venue",
                            "label": "Venue / Agency",
                            "type": "text",
                            "required": True,
                        },
                        {
                            "name": "year",
                            "label": "Year",
                            "type": "number",
                            "required": True,
                            "default": "2026",
                        },
                    ],
                }
            ],
        }

    if sec == "naac":
        ev = get_tenant_bucket(tenant_id, "faculty_naac", DEFAULT_FAC_NAAC)
        return {
            "page_title": "NAAC Evidence",
            "subtitle": "Submit criterion evidence for HOD and NAAC Cell verification.",
            "sections": [
                {
                    "title": "Submitted Evidence",
                    "columns": ["Ref", "Cycle", "Criterion", "Title", "Status"],
                    "rows": [
                        [e["id"], e["cycle_id"], e["criterion"], e["title"], e["status"]]
                        for e in ev
                    ],
                }
            ],
            "forms": [
                {
                    "title": "Submit NAAC Evidence",
                    "action": "fac-naac",
                    "action_url": "/faculty?section=naac",
                    "submit_label": "Submit Evidence",
                    "fields": [
                        {
                            "name": "cycle_id",
                            "label": "Accreditation Cycle",
                            "type": "select",
                            "required": True,
                            "options": ["NAAC-C3", "NAAC-C4"],
                        },
                        {
                            "name": "criterion",
                            "label": "Criterion",
                            "type": "select",
                            "required": True,
                            "options": [
                                "Criterion I",
                                "Criterion II",
                                "Criterion III",
                                "Criterion IV",
                                "Criterion V",
                                "Criterion VI",
                                "Criterion VII",
                            ],
                        },
                        {
                            "name": "title",
                            "label": "Evidence Title",
                            "type": "text",
                            "required": True,
                        },
                    ],
                }
            ],
        }

    if sec == "leaves":
        leaves = get_tenant_bucket(tenant_id, "faculty_leaves", DEFAULT_FAC_LEAVES)
        return {
            "page_title": "Leave Requests",
            "subtitle": "Apply for casual, earned, or medical leave.",
            "sections": [
                {
                    "title": "My Leave History",
                    "columns": ["Ref", "From", "To", "Type", "Reason", "Status"],
                    "rows": [
                        [
                            lv["id"],
                            lv["from_date"],
                            lv["to_date"],
                            lv["type"],
                            lv["reason"],
                            lv["status"],
                        ]
                        for lv in leaves
                    ],
                }
            ],
            "forms": [
                {
                    "title": "Apply for Leave",
                    "action": "fac-leave",
                    "action_url": "/faculty?section=leaves",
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
                            "name": "type",
                            "label": "Leave Type",
                            "type": "select",
                            "required": True,
                            "options": ["Casual", "Earned", "Medical", "On-Duty"],
                        },
                        {"name": "reason", "label": "Reason", "type": "textarea", "required": True},
                    ],
                }
            ],
        }

    if sec == "payslips":
        return {
            "page_title": "My Payslips",
            "subtitle": "Monthly salary statements for Dr. Priya Nair (EMP-CSE-014).",
            "sections": [
                {
                    "title": "Salary Statements",
                    "columns": ["Period", "Basic", "Allowances", "Deductions", "Net Pay", "Days"],
                    "rows": [
                        ["2026-12", "₹85,000.00", "₹17,000.00", "₹8,500.00", "₹93,500.00", "30"],
                        ["2026-11", "₹85,000.00", "₹17,000.00", "₹8,500.00", "₹93,500.00", "30"],
                    ],
                }
            ],
        }

    if sec == "notifications":
        return {
            "page_title": "Notifications",
            "subtitle": "Circulars, HOD updates, and academic alerts.",
            "sections": [
                {
                    "title": "Recent Alerts",
                    "columns": ["Date", "From", "Subject", "Status"],
                    "rows": [
                        ["2026-12-27", "HOD CSE", "Internal Assessment Review Meeting", "Unread"],
                        ["2026-12-22", "Exam Cell", "Invigilation Duty Roster Published", "Read"],
                    ],
                }
            ],
        }

    return {
        "page_title": "Faculty Dashboard",
        "subtitle": "Department of Computer Science & Engineering - Dr. Priya Nair",
        "kpis": [
            {"label": "Assigned Courses", "value": "3", "sub": "10 hrs/week"},
            {"label": "Pending Evaluations", "value": "14", "sub": "CS301 Assignment 2"},
            {"label": "Avg Class Attendance", "value": "87.2%", "sub": "This semester"},
            {"label": "Leave Balance", "value": "9 days", "sub": "Casual + Earned"},
        ],
        "sections": [
            {
                "title": "Today's Classes",
                "columns": ["Time", "Course", "Section", "Room", "Action"],
                "rows": [
                    ["09:00-10:00", "CS301 Database Systems", "V-A", "CS-201", "Attendance Marked"],
                    ["14:00-16:00", "CS305 DBMS Lab", "V-A", "Lab-3", "Pending Marking"],
                ],
            }
        ],
    }


def get_hod_section(*, tenant_id: str, section: str) -> dict[str, Any]:
    """Return complete view-model dict for every HOD sidebar module."""
    sec = section or "overview"

    if sec == "faculty":
        return {
            "page_title": "Department Faculty",
            "subtitle": "Teaching load, availability, and advisor assignments.",
            "sections": [
                {
                    "title": "Faculty Roster (CSE)",
                    "columns": ["ID", "Name", "Designation", "Load (hrs/wk)", "Status"],
                    "rows": [
                        ["EMP-CSE-014", "Dr. Priya Nair", "Associate Professor", "10", "Active"],
                        ["EMP-CSE-019", "Dr. Arjun Menon", "Assistant Professor", "12", "Active"],
                        [
                            "EMP-CSE-022",
                            "Prof. Sneha Iyer",
                            "Assistant Professor",
                            "12",
                            "On Leave",
                        ],
                    ],
                }
            ],
        }

    if sec == "students":
        return {
            "page_title": "Department Students",
            "subtitle": "Student cohorts, current semesters, and advising roster.",
            "sections": [
                {
                    "title": "Department Student Directory",
                    "columns": ["Roll #", "Name", "Programme", "Semester", "Status"],
                    "rows": [
                        ["24CSE042", "Aarav Sharma", "B.Tech CSE", "Sem 5", "Active"],
                        ["24CSE045", "Meera Nair", "B.Tech CSE", "Sem 5", "Active"],
                    ],
                }
            ],
        }

    if sec == "timetable":
        return {
            "page_title": "Department Timetable",
            "subtitle": "Weekly classroom schedule across department sections.",
            "sections": [
                {
                    "title": "Weekly Department Schedule",
                    "columns": ["Day", "Time", "Course", "Room", "Faculty"],
                    "rows": [
                        ["MON", "09:00-10:00", "CS301 DBMS", "CS-201", "Dr. Priya Nair"],
                        ["TUE", "10:00-11:00", "CS302 OS", "CS-202", "Dr. Arjun Menon"],
                    ],
                }
            ],
        }

    if sec == "mentoring":
        return {
            "page_title": "Department Mentoring",
            "subtitle": "Mentor-mentee logs and student counselling sessions.",
            "sections": [
                {
                    "title": "Recent Mentoring Logs",
                    "columns": ["Mentor", "Student", "Date", "Summary", "Follow-up"],
                    "rows": [
                        [
                            "Dr. Priya Nair",
                            "Aarav Sharma",
                            "2026-12-20",
                            "Mid-sem review",
                            "Track DBMS lab scores",
                        ],
                    ],
                }
            ],
        }

    if sec == "academics":
        return {
            "page_title": "Curriculum & Allocation",
            "subtitle": "Manage subject-to-faculty allocation across semesters.",
            "sections": [
                {
                    "title": "Current Semester Allocations",
                    "columns": ["Code", "Course", "Section", "Assigned Faculty", "Status"],
                    "rows": [
                        ["CS301", "Database Management Systems", "V-A", "Dr. Priya Nair", "Active"],
                        ["CS302", "Operating Systems", "V-A", "Dr. Arjun Menon", "Active"],
                        ["CS303", "Computer Networks", "V-A", "Prof. Sneha Iyer", "Active"],
                    ],
                }
            ],
            "forms": [
                {
                    "title": "Reassign Faculty",
                    "action": "hod-allocate",
                    "action_url": "/hod?section=academics",
                    "submit_label": "Update Allocation",
                    "fields": [
                        {
                            "name": "course",
                            "label": "Course Code",
                            "type": "select",
                            "required": True,
                            "options": ["CS301", "CS302", "CS303", "CS304"],
                        },
                        {
                            "name": "faculty_name",
                            "label": "Faculty",
                            "type": "select",
                            "required": True,
                            "options": ["Dr. Priya Nair", "Dr. Arjun Menon", "Prof. Sneha Iyer"],
                        },
                    ],
                }
            ],
        }

    if sec == "attendance":
        return {
            "page_title": "Attendance Monitoring",
            "subtitle": "Department-wide attendance compliance and low-attendance alerts.",
            "kpis": [
                {"label": "Department Avg", "value": "86.1%", "sub": "Target: 75%"},
                {"label": "Below 75%", "value": "9 students", "sub": "Counseling flagged"},
            ],
            "sections": [
                {
                    "title": "Section-wise Summary",
                    "columns": ["Batch", "Section", "Avg Attendance", "At-Risk Count"],
                    "rows": [
                        ["Sem III", "A", "88.2%", "2"],
                        ["Sem V", "A", "86.4%", "3"],
                        ["Sem VII", "A", "83.7%", "4"],
                    ],
                }
            ],
        }

    if sec == "results":
        return {
            "page_title": "Results Review",
            "subtitle": "Verify internal marks and semester pass rates before publication.",
            "sections": [
                {
                    "title": "Course Pass Summary",
                    "columns": ["Code", "Course", "Appeared", "Passed", "Pass %"],
                    "rows": [
                        ["CS201", "Data Structures", "62", "59", "95.2%"],
                        ["CS202", "Computer Organization", "62", "56", "90.3%"],
                        ["CS204", "Discrete Mathematics", "62", "54", "87.1%"],
                    ],
                }
            ],
        }

    if sec == "approvals":
        approvals = get_tenant_bucket(tenant_id, "hod_approvals", DEFAULT_HOD_APPROVALS)
        return {
            "page_title": "Approvals & Leaves",
            "subtitle": "Approve or reject pending faculty leave and correction requests.",
            "sections": [
                {
                    "title": "Approval Queue",
                    "columns": ["Ref", "Type", "Submitted By", "Date", "Status"],
                    "rows": [
                        [a["id"], a["kind"], a["submitted_by"], a["date"], a["status"]]
                        for a in approvals
                    ],
                }
            ],
            "forms": [
                {
                    "title": "Decide Request",
                    "action": "hod-decide",
                    "action_url": "/hod?section=approvals",
                    "submit_label": "Record Decision",
                    "fields": [
                        {
                            "name": "request_id",
                            "label": "Request ID",
                            "type": "select",
                            "required": True,
                            "options": [a["id"] for a in approvals],
                        },
                        {
                            "name": "decision",
                            "label": "Decision",
                            "type": "select",
                            "required": True,
                            "options": ["Approved", "Rejected"],
                        },
                    ],
                }
            ],
        }

    if sec == "naac":
        ev = get_tenant_bucket(tenant_id, "faculty_naac", DEFAULT_FAC_NAAC)
        return {
            "page_title": "NAAC Verification",
            "subtitle": "Verify departmental evidence before forwarding to NAAC Cell.",
            "sections": [
                {
                    "title": "Department Evidence Queue",
                    "columns": ["Ref", "Cycle", "Criterion", "Title", "Status"],
                    "rows": [
                        [e["id"], e["cycle_id"], e["criterion"], e["title"], e["status"]]
                        for e in ev
                    ],
                }
            ],
            "forms": [
                {
                    "title": "Verify Evidence",
                    "action": "hod-naac-decide",
                    "action_url": "/hod?section=naac",
                    "submit_label": "Update Status",
                    "fields": [
                        {
                            "name": "evidence_id",
                            "label": "Evidence ID",
                            "type": "select",
                            "required": True,
                            "options": [e["id"] for e in ev],
                        },
                        {
                            "name": "status",
                            "label": "Decision",
                            "type": "select",
                            "required": True,
                            "options": ["HOD Verified", "Returned for Revision"],
                        },
                    ],
                }
            ],
        }

    if sec == "resources":
        return {
            "page_title": "Department Resources",
            "subtitle": "Read-only departmental transport, hostel welfare, and budget oversight.",
            "kpis": [
                {"label": "Transport Routes", "value": "4", "sub": "Department students enrolled"},
                {"label": "Hostel Blocks", "value": "3", "sub": "118 CSE residents"},
                {"label": "Pending Budgets", "value": "2", "sub": "Lab equipment upgrades"},
            ],
            "sections": [
                {
                    "title": "Transport Overview (Read-Only)",
                    "columns": ["Route", "Bus No.", "Students", "Status"],
                    "rows": [
                        ["Route R-04", "KA-01-F-4021", "26", "Active"],
                        ["Route R-07", "KA-01-F-4055", "18", "Active"],
                    ],
                },
                {
                    "title": "Hostel Overview (Read-Only)",
                    "columns": ["Block", "Warden", "CSE Residents", "Occupancy"],
                    "rows": [
                        ["Block A", "Mr. Suresh Naik", "48", "92%"],
                        ["Block B", "Mr. Rajesh Kulkarni", "70", "96%"],
                    ],
                },
            ],
        }

    if sec == "payslips":
        return {
            "page_title": "My Payslips",
            "subtitle": "Monthly salary statements for Dr. Rajesh Verma (EMP-CSE-001).",
            "sections": [
                {
                    "title": "Salary Statements",
                    "columns": ["Period", "Basic", "Allowances", "Deductions", "Net Pay", "Days"],
                    "rows": [
                        [
                            "2026-12",
                            "₹1,20,000.00",
                            "₹24,000.00",
                            "₹12,000.00",
                            "₹1,32,000.00",
                            "30",
                        ],
                    ],
                }
            ],
        }

    if sec == "placements":
        return {
            "page_title": "Department Placements & Internships",
            "subtitle": "Campus recruitment drives, student offers, and internship tracking.",
            "sections": [
                {
                    "title": "Active Placement Drives",
                    "columns": ["Employer", "Role", "Min CGPA", "CTC (LPA)", "Status"],
                    "rows": [
                        ["Zoho Labs", "Software Engineer", "7.0", "10.5", "Open"],
                        ["Infosys SP", "Specialist Programmer", "7.5", "9.5", "Open"],
                    ],
                }
            ],
        }

    if sec == "notices":
        notices = get_tenant_bucket(tenant_id, "hod_notices", DEFAULT_HOD_NOTICES)
        return {
            "page_title": "Department Notices",
            "subtitle": "Publish announcements to department faculty and students.",
            "sections": [
                {
                    "title": "Published Notices",
                    "columns": ["Ref", "Title", "Audience", "Date", "Status"],
                    "rows": [
                        [n["id"], n["title"], n["audience"], n["date"], n["status"]]
                        for n in notices
                    ],
                }
            ],
            "forms": [
                {
                    "title": "Publish Department Notice",
                    "action": "hod-notice",
                    "action_url": "/hod?section=notices",
                    "submit_label": "Publish Notice",
                    "fields": [
                        {
                            "name": "title",
                            "label": "Notice Title",
                            "type": "text",
                            "required": True,
                        },
                        {
                            "name": "audience",
                            "label": "Audience",
                            "type": "select",
                            "required": True,
                            "options": ["All", "Faculty", "Students"],
                        },
                    ],
                }
            ],
        }

    return {
        "page_title": "HOD Dashboard",
        "subtitle": "Department of Computer Science & Engineering - Dr. Rajesh Verma",
        "kpis": [
            {"label": "Department Faculty", "value": "24", "sub": "22 active today"},
            {"label": "Enrolled Students", "value": "480", "sub": "Semesters I-VIII"},
            {"label": "Pending Approvals", "value": "5", "sub": "3 leaves, 2 NAAC"},
            {"label": "Avg Attendance", "value": "86.1%", "sub": "Department-wide"},
        ],
        "sections": [
            {
                "title": "Pending Department Approvals",
                "columns": ["Ref", "Type", "Submitted By", "Date", "Status"],
                "rows": [
                    ["APV-112", "Faculty Leave", "Dr. Priya Nair", "2026-12-27", "Pending"],
                    ["NEV-401", "NAAC Evidence", "Dr. Priya Nair", "2026-12-26", "Pending"],
                ],
            }
        ],
    }


def perform_faculty_hod_action(
    *,
    tenant_id: str,
    role: str,
    action: str,
    payload: dict[str, Any],
) -> ActionResult:
    """Validate and execute all Faculty and HOD fixture actions."""
    today_iso = date.today().isoformat()

    if role == "faculty":
        if action == "fac-naac":
            title = str(payload.get("title") or "").strip()
            criterion = str(payload.get("criterion") or "").strip()
            cycle_id = str(payload.get("cycle_id") or "NAAC-C3").strip()
            if len(title) < 3:
                return ActionResult(False, "Evidence title is required.")
            rec = append_tenant_item(
                tenant_id,
                "faculty_naac",
                {
                    "cycle_id": cycle_id,
                    "criterion": criterion,
                    "title": title,
                    "status": "Submitted",
                },
                DEFAULT_FAC_NAAC,
            )
            return ActionResult(
                True, f"NAAC evidence {rec['id']} submitted for review.", record_id=rec["id"]
            )

        if action == "fac-eval":
            sub_id = str(payload.get("submission_id") or "").strip()
            marks_raw = str(payload.get("marks") or "").strip()
            try:
                marks_val = float(marks_raw)
            except ValueError:
                return ActionResult(False, "Marks must be a valid number.")
            if not 0 <= marks_val <= 100:
                return ActionResult(False, "Marks must be between 0 and 100.")
            rec = append_tenant_item(
                tenant_id,
                "faculty_evals",
                {
                    "submission_id": sub_id,
                    "marks": str(int(marks_val) if marks_val.is_integer() else marks_val),
                    "grade": str(payload.get("grade") or "A").strip(),
                    "status": str(payload.get("status") or "Evaluated").strip(),
                    "feedback": str(payload.get("feedback") or "").strip() or "-",
                },
                DEFAULT_FAC_EVALS,
            )
            return ActionResult(True, f"Evaluation {rec['id']} saved.", record_id=rec["id"])

        if action == "fac-attendance":
            count_raw = str(payload.get("present_count") or "").strip()
            if not count_raw.isdigit() or int(count_raw) < 0:
                return ActionResult(False, "Students present must be a non-negative integer.")
            return ActionResult(
                True,
                f"Attendance saved for {payload.get('course')} "
                f"({payload.get('period')}): {count_raw} present.",
            )

        if action == "fac-material":
            title = str(payload.get("title") or "").strip()
            if len(title) < 3:
                return ActionResult(False, "Material title is required.")
            rec = append_tenant_item(
                tenant_id,
                "faculty_materials",
                {
                    "course": str(payload.get("course") or "CS301"),
                    "title": title,
                    "kind": str(payload.get("kind") or "PDF"),
                    "uploaded": today_iso,
                },
                DEFAULT_FAC_MATERIALS,
            )
            return ActionResult(True, f"Material {rec['id']} published.", record_id=rec["id"])

        if action == "fac-marks":
            marks_raw = str(payload.get("marks") or "").strip()
            try:
                m = float(marks_raw)
            except ValueError:
                return ActionResult(False, "Marks must be numeric.")
            if not 0 <= m <= 30:
                return ActionResult(False, "Internal marks must be between 0 and 30.")
            rec = append_tenant_item(
                tenant_id,
                "faculty_marks",
                {
                    "student_id": str(payload.get("student_id") or "").strip(),
                    "course": str(payload.get("course") or "CS301"),
                    "assessment": str(payload.get("assessment") or "IA-1"),
                    "marks": f"{int(m) if m.is_integer() else m} / 30",
                    "status": "Saved",
                },
                DEFAULT_FAC_MARKS,
            )
            return ActionResult(True, f"Marks {rec['id']} saved.", record_id=rec["id"])

        if action == "fac-research":
            title = str(payload.get("title") or "").strip()
            if len(title) < 3:
                return ActionResult(False, "Research title is required.")
            rec = append_tenant_item(
                tenant_id,
                "faculty_research",
                {
                    "title": title,
                    "kind": str(payload.get("kind") or "Journal"),
                    "venue": str(payload.get("venue") or "").strip(),
                    "year": str(payload.get("year") or "2026"),
                    "status": "Submitted",
                },
                DEFAULT_FAC_RESEARCH,
            )
            return ActionResult(True, f"Research record {rec['id']} saved.", record_id=rec["id"])

        if action == "fac-leave":
            from_d = str(payload.get("from_date") or "").strip()
            to_d = str(payload.get("to_date") or "").strip()
            reason = str(payload.get("reason") or "").strip()
            if not from_d or not to_d or to_d < from_d or len(reason) < 3:
                return ActionResult(False, "Provide valid dates and a reason.")
            rec = append_tenant_item(
                tenant_id,
                "faculty_leaves",
                {
                    "from_date": from_d,
                    "to_date": to_d,
                    "type": str(payload.get("type") or "Casual"),
                    "reason": reason,
                    "status": "Pending",
                },
                DEFAULT_FAC_LEAVES,
            )
            return ActionResult(True, f"Leave request {rec['id']} submitted.", record_id=rec["id"])

    if role == "hod":
        if action == "hod-notice":
            title = str(payload.get("title") or "").strip()
            if len(title) < 3:
                return ActionResult(False, "Notice title is required.")
            rec = append_tenant_item(
                tenant_id,
                "hod_notices",
                {
                    "title": title,
                    "audience": str(payload.get("audience") or "All").strip(),
                    "date": today_iso,
                    "status": "Published",
                },
                DEFAULT_HOD_NOTICES,
            )
            return ActionResult(True, f"Notice {rec['id']} published.", record_id=rec["id"])

        if action == "hod-allocate":
            return ActionResult(
                True,
                f"Updated allocation: {payload.get('course')} "
                f"assigned to {payload.get('faculty_name')}.",
            )

        if action == "hod-decide":
            req_id = str(payload.get("request_id") or "").strip()
            decision = str(payload.get("decision") or "").strip()
            if decision not in {"Approved", "Rejected"}:
                return ActionResult(False, "Invalid decision.")
            updated = update_tenant_item(
                tenant_id, "hod_approvals", req_id, {"status": decision}, DEFAULT_HOD_APPROVALS
            )
            if updated is None:
                return ActionResult(False, f"Request {req_id} not found.")
            return ActionResult(True, f"Request {req_id} marked {decision}.", record_id=req_id)

        if action == "hod-naac-decide":
            ev_id = str(payload.get("evidence_id") or "").strip()
            status = str(payload.get("status") or "").strip()
            if status not in {"HOD Verified", "Returned for Revision"}:
                return ActionResult(False, "Invalid verification status.")
            updated = update_tenant_item(
                tenant_id, "faculty_naac", ev_id, {"status": status}, DEFAULT_FAC_NAAC
            )
            if updated is None:
                return ActionResult(False, f"Evidence {ev_id} not found.")
            return ActionResult(True, f"Evidence {ev_id} updated to {status}.", record_id=ev_id)

    return ActionResult(False, f"Unsupported action: {action}")
