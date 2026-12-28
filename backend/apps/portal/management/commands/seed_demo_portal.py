from __future__ import annotations

import uuid
from datetime import date, time, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.academic.models import (
    AcademicRegulation,
    AcademicYear,
    Course,
    CourseOffering,
    CourseRegistration,
    Programme,
    Semester,
)
from apps.accreditation.models import AccreditationCycle, AccreditationMetric, EvidenceItem
from apps.admission.models import (
    AdmissionApplication,
    AdmissionCycle,
    AdmissionEnquiry,
    EntranceExamScore,
    SeatMatrix,
    StudentGuardian,
    StudentRecord,
)
from apps.alumni.models import AlumniDonation, AlumniEvent, AlumniMentorship, AlumniProfile
from apps.campus_ops.models import (
    Facility,
    FacilityBooking,
    HostelAllocation,
    HostelRoom,
    InventoryItem,
    LibraryBook,
    LibraryLoan,
    TransportPass,
    TransportRoute,
    VisitorLog,
)
from apps.communication.models import Circular, CommunicationTemplate
from apps.core.rls import tenant_atomic
from apps.examination.models import (
    ExamEligibility,
    ExamMarksEntry,
    ExamSchedule,
    ExamSession,
    HallTicket,
    StudentSemesterResult,
)
from apps.finance.models import (
    DepartmentBudget,
    FeeHead,
    FeeInvoice,
    FeeReceipt,
    FeeStructure,
    PaymentTransaction,
    StudentFeeAccount,
)
from apps.graduation.models import ConvocationEvent, DegreeCertificate, GraduationClearance
from apps.hr.models import (
    Employee,
    JobApplication,
    JobPosting,
    LeaveRequest,
    LeaveType,
    PayrollRun,
    Payslip,
    StaffAttendance,
)
from apps.placement.models import (
    DriveApplication,
    Employer,
    InternshipLog,
    PlacementDrive,
    PlacementOffer,
)
from apps.portal.common import REVERSE_PORTAL_ROLE_CODE
from apps.research.models import PatentRecord, PhdScholar, Publication, ResearchGrant
from apps.student_dev.models import (
    AntiRaggingIncident,
    CounsellingSession,
    GrievanceTicket,
    MentoringLog,
    StudentSurvey,
    WelfareApplication,
)
from apps.system.models import (
    ApprovalWorkflow,
    Campus,
    Department,
    DpdpConsent,
    DpdpDataRequest,
    Institution,
    Permission,
    Role,
    RolePermission,
    User,
    UserRoleAssignment,
)
from apps.system.permissions_catalog import seed_institution_default_roles
from apps.teaching.models import (
    Assignment,
    Classroom,
    ClassSession,
    CourseMaterial,
    Quiz,
    StudentAttendance,
    TimetableSlot,
)

DEMO_USERS: tuple[tuple[str, str, str], ...] = (
    ("student@cms.edu", "Aarav Sharma", "student"),
    ("faculty@cms.edu", "Dr. Ananya Rao", "faculty"),
    ("hod@cms.edu", "Dr. S. Raghavan", "hod"),
    ("academic@cms.edu", "Prof. Meera Iyer", "academic_admin"),
    ("principal@cms.edu", "Dr. Vikram Deshmukh", "principal"),
    ("parent@cms.edu", "Rajesh Sharma", "parent"),
    ("naac@cms.edu", "Dr. Kavita Menon", "naac"),
    ("library@cms.edu", "K. Sundaram", "library"),
    ("admin@cms.edu", "System Administrator", "super_admin"),
    ("staff@cms.edu", "Suresh Nair", "non_teaching_staff"),
    ("exam@cms.edu", "Dr. P. Narayanan", "exam_controller"),
    ("accountant@cms.edu", "R. Venkataraman", "accountant"),
)

ROLE_PERMISSIONS: dict[str, tuple[str, ...]] = {
    "STUDENT": (
        "academic.view",
        "tl.view",
        "exam.view",
        "finance.view",
        "campus_ops.view",
        "comm.circular.view",
        "admission.view",
        "placement.view",
        "research.view",
        "graduation.view",
        "alumni.view",
        "student_dev.view",
        "system.approval.view",
        "system.approval.submit",
        "system.dpdp.view",
        "system.dpdp.manage",
        "system.document.view",
    ),
    "FACULTY": (
        "academic.view",
        "tl.view",
        "tl.manage",
        "exam.view",
        "hr.view",
        "research.view",
        "research.manage",
        "student_dev.view",
        "student_dev.manage",
        "comm.circular.view",
        "campus_ops.view",
        "system.approval.view",
        "system.approval.submit",
        "system.document.view",
        "system.dpdp.view",
    ),
    "HOD": (
        "academic.view",
        "academic.manage",
        "tl.view",
        "tl.manage",
        "exam.view",
        "hr.view",
        "hr.manage",
        "research.view",
        "research.manage",
        "accreditation.view",
        "accreditation.manage",
        "student_dev.view",
        "student_dev.manage",
        "placement.view",
        "comm.circular.view",
        "comm.circular.manage",
        "campus_ops.view",
        "system.approval.view",
        "system.approval.decide",
        "system.dpdp.view",
    ),
    "ACADEMIC_ADMIN": (
        "academic.view",
        "academic.manage",
        "admission.view",
        "admission.manage",
        "tl.view",
        "tl.manage",
        "graduation.view",
        "graduation.manage",
        "comm.circular.view",
        "comm.circular.manage",
        "system.department.view",
        "system.campus.view",
        "system.approval.view",
        "system.approval.decide",
        "system.dpdp.view",
    ),
    "EXAM_CONTROLLER": (
        "exam.view",
        "exam.manage",
        "academic.view",
        "graduation.view",
        "graduation.manage",
        "finance.view",
        "comm.circular.view",
        "comm.circular.manage",
        "system.approval.view",
        "system.approval.decide",
        "system.dpdp.view",
    ),
    "ACCOUNTANT": (
        "finance.view",
        "finance.manage",
        "hr.view",
        "hr.manage",
        "admission.view",
        "student_dev.view",
        "student_dev.manage",
        "exam.view",
        "comm.circular.view",
        "system.audit.view",
        "system.approval.view",
        "system.approval.decide",
        "system.dpdp.view",
    ),
    "PRINCIPAL": (
        "system.institution.view",
        "system.campus.view",
        "system.department.view",
        "system.user.view",
        "system.role.view",
        "system.approval.view",
        "system.approval.decide",
        "system.audit.view",
        "system.document.view",
        "system.dpdp.view",
        "comm.circular.view",
        "comm.circular.manage",
        "academic.view",
        "hr.view",
        "hr.manage",
        "finance.view",
        "admission.view",
        "tl.view",
        "exam.view",
        "campus_ops.view",
        "student_dev.view",
        "student_dev.manage",
        "placement.view",
        "placement.manage",
        "research.view",
        "research.manage",
        "graduation.view",
        "graduation.manage",
        "alumni.view",
        "alumni.manage",
        "accreditation.view",
        "accreditation.manage",
    ),
    "NAAC": (
        "accreditation.view",
        "accreditation.manage",
        "academic.view",
        "research.view",
        "placement.view",
        "alumni.view",
        "graduation.view",
        "student_dev.view",
        "hr.view",
        "comm.circular.view",
        "system.document.view",
        "system.audit.view",
        "system.dpdp.view",
    ),
    "LIBRARIAN": (
        "campus_ops.view",
        "campus_ops.manage",
        "graduation.view",
        "comm.circular.view",
        "system.approval.view",
        "system.dpdp.view",
    ),
    "NON_TEACHING_STAFF": (
        "campus_ops.view",
        "campus_ops.manage",
        "hr.view",
        "comm.circular.view",
        "system.approval.view",
        "system.approval.submit",
        "system.dpdp.view",
    ),
    "PARENT": (
        "academic.view",
        "tl.view",
        "exam.view",
        "finance.view",
        "campus_ops.view",
        "comm.circular.view",
        "student_dev.view",
        "placement.view",
        "system.dpdp.view",
    ),
}


class Command(BaseCommand):
    help = "Idempotently seed demo portal users and sample cross-module records."

    def handle(self, *args, **options) -> None:
        with transaction.atomic():
            inst, _ = Institution.objects.get_or_create(
                code="DEMO01",
                defaults={
                    "name": "Demo College of Engineering",
                    "slug": "demo-01",
                    "dpdp_dpo_email": "dpo@demo01.edu",
                },
            )
            with tenant_atomic(inst.id):
                seed_institution_default_roles(inst)
                campus, _ = Campus.objects.get_or_create(
                    institution=inst,
                    code="MAIN",
                    defaults={"name": "Main Campus", "city": "Bengaluru", "is_main": True},
                )
                dept_cse, _ = Department.objects.get_or_create(
                    institution=inst,
                    code="DEPT-CSE",
                    defaults={
                        "campus": campus,
                        "name": "Computer Science & Engineering",
                        "department_type": Department.DepartmentType.ACADEMIC,
                    },
                )
                Department.objects.get_or_create(
                    institution=inst,
                    code="DEPT-ADM",
                    defaults={
                        "campus": campus,
                        "name": "Administration Office",
                        "department_type": Department.DepartmentType.ADMIN,
                    },
                )

                perm_by_code = {p.code: p for p in Permission.objects.all()}
                created_users: dict[str, User] = {}
                for email, full_name, portal_role in DEMO_USERS:
                    role_code = REVERSE_PORTAL_ROLE_CODE[portal_role]
                    role, _ = Role.objects.get_or_create(
                        institution=inst,
                        code=role_code,
                        defaults={"name": role_code.replace("_", " ").title(), "is_active": True},
                    )
                    for p_code in ROLE_PERMISSIONS.get(role_code, ()):
                        perm = perm_by_code.get(p_code)
                        if perm is not None:
                            RolePermission.objects.get_or_create(
                                institution=inst, role=role, permission=perm
                            )
                    user = User.objects.filter(email=email).first()
                    if user is None:
                        user = User.objects.create_user(
                            email=email,
                            password="demo123",  # noqa: S106
                            full_name=full_name,
                            institution=inst,
                        )
                    UserRoleAssignment.objects.get_or_create(
                        institution=inst,
                        user=user,
                        role=role,
                        campus=None,
                        department=None,
                        defaults={"is_active": True},
                    )
                    created_users[portal_role] = user

                stu_user = created_users["student"]
                fac_user = created_users["faculty"]
                hod_user = created_users["hod"]
                if dept_cse.head_user_id is None:
                    dept_cse.head_user = hod_user
                    dept_cse.save(update_fields=["head_user", "updated_at"])

                prog, _ = Programme.objects.get_or_create(
                    institution=inst,
                    code="BTECH-CSE",
                    defaults={
                        "name": "Computer Science & Engineering",
                        "degree_level": Programme.DegreeLevel.UG,
                        "department": dept_cse,
                        "duration_years": 4,
                        "total_semesters": 8,
                    },
                )
                AcademicRegulation.objects.get_or_create(
                    institution=inst,
                    code="R22",
                    defaults={"name": "Regulation 2022", "programme": prog},
                )
                ay, _ = AcademicYear.objects.get_or_create(
                    institution=inst,
                    code="2026-27",
                    defaults={
                        "name": "AY 2026-27",
                        "start_date": date(2026, 7, 1),
                        "end_date": date(2027, 6, 30),
                        "is_current": True,
                    },
                )
                sem, _ = Semester.objects.get_or_create(
                    institution=inst,
                    academic_year=ay,
                    code="SEM-5",
                    defaults={
                        "name": "Semester 5",
                        "term_number": 5,
                        "start_date": date(2026, 7, 1),
                        "end_date": date(2026, 12, 31),
                        "registration_open": True,
                        "is_current": True,
                    },
                )

                stu_rec, _ = StudentRecord.objects.get_or_create(
                    institution=inst,
                    admission_number="ADM-2024-001",
                    defaults={
                        "user": stu_user,
                        "full_name": stu_user.full_name,
                        "email": stu_user.email,
                        "phone": "+91 9876543210",
                        "programme_id": prog.id,
                        "department_id": dept_cse.id,
                        "admission_year": 2024,
                        "current_semester": 5,
                        "roll_number": "CS24001",
                    },
                )
                StudentGuardian.objects.get_or_create(
                    institution=inst,
                    student=stu_rec,
                    name="Rajesh Sharma",
                    defaults={
                        "relation": "Father",
                        "phone": "+91 9800000001",
                        "email": "parent@cms.edu",
                        "is_primary": True,
                    },
                )

                fac_emp, _ = Employee.objects.get_or_create(
                    institution=inst,
                    employee_code="EMP-FAC-101",
                    defaults={
                        "user": fac_user,
                        "full_name": fac_user.full_name,
                        "email": fac_user.email,
                        "department": dept_cse,
                        "designation": "Associate Professor",
                        "date_of_joining": date(2021, 8, 1),
                        "base_salary": Decimal("85000.00"),
                    },
                )
                lt, _ = LeaveType.objects.get_or_create(
                    institution=inst,
                    code="CL",
                    defaults={"name": "Casual Leave", "annual_quota_days": Decimal("12.0")},
                )
                if not LeaveRequest.objects.filter(institution=inst, employee=fac_emp).exists():
                    LeaveRequest.objects.create(
                        institution=inst,
                        employee=fac_emp,
                        leave_type=lt,
                        start_date=date(2026, 12, 30),
                        end_date=date(2026, 12, 31),
                        days_count=Decimal("2.0"),
                        reason="Academic conference travel",
                    )

                room_301, _ = Classroom.objects.get_or_create(
                    institution=inst,
                    code="LH-301",
                    defaults={"name": "Lecture Hall 301", "capacity": 70},
                )
                courses_spec = [
                    ("CS501", "Operating Systems", Decimal("4.0"), 1, time(9, 0), time(10, 0)),
                    (
                        "CS502",
                        "Database Management Systems",
                        Decimal("4.0"),
                        2,
                        time(10, 0),
                        time(11, 0),
                    ),
                    ("CS503", "Computer Networks", Decimal("3.0"), 3, time(11, 0), time(12, 0)),
                    ("CS504", "Software Engineering", Decimal("3.0"), 4, time(14, 0), time(15, 0)),
                ]
                course_objs: list[Course] = []
                for idx, (c_code, c_title, credits, dow, t1, t2) in enumerate(courses_spec):
                    course, _ = Course.objects.get_or_create(
                        institution=inst,
                        code=c_code,
                        defaults={"title": c_title, "credits": credits},
                    )
                    course_objs.append(course)
                    off, _ = CourseOffering.objects.get_or_create(
                        institution=inst,
                        semester=sem,
                        course=course,
                        section="A",
                        defaults={"faculty_user": fac_user, "max_capacity": 60},
                    )
                    CourseRegistration.objects.get_or_create(
                        institution=inst,
                        course_offering=off,
                        student_user_id=stu_user.id,
                        defaults={"semester": sem, "credits_snapshot": credits},
                    )
                    if not TimetableSlot.objects.filter(
                        institution=inst, course_offering_id=off.id
                    ).exists():
                        TimetableSlot.objects.create(
                            institution=inst,
                            course_offering_id=off.id,
                            classroom=room_301,
                            day_of_week=dow,
                            start_time=t1,
                            end_time=t2,
                            faculty_user_id=fac_user.id,
                        )
                    cs, _ = ClassSession.objects.get_or_create(
                        institution=inst,
                        course_offering_id=off.id,
                        session_date=timezone.now().date() - timedelta(days=idx),
                        defaults={
                            "topic": f"{c_title} Unit 1",
                            "conducted_by_id": fac_user.id,
                        },
                    )
                    StudentAttendance.objects.get_or_create(
                        institution=inst,
                        class_session=cs,
                        student_user_id=stu_user.id,
                        defaults={"status": StudentAttendance.Status.PRESENT},
                    )
                    if not Assignment.objects.filter(
                        institution=inst, course_offering_id=off.id
                    ).exists():
                        Assignment.objects.create(
                            institution=inst,
                            course_offering_id=off.id,
                            title=f"{c_code} Lab Exercise 1",
                            instructions=f"Submit report for {c_title}.",
                            due_at=timezone.now() + timedelta(days=5 + idx),
                            max_marks=Decimal("20.00"),
                        )

                # Examination
                es, _ = ExamSession.objects.get_or_create(
                    institution=inst,
                    code="ENDSEM-DEC26",
                    defaults={
                        "semester_id": sem.id,
                        "name": "End Semester Examination Dec 2026",
                        "start_date": date(2027, 1, 15),
                        "end_date": date(2027, 1, 25),
                        "results_published": True,
                        "published_at": timezone.now(),
                    },
                )
                for idx, course in enumerate(course_objs):
                    ExamSchedule.objects.get_or_create(
                        institution=inst,
                        exam_session=es,
                        course_id=course.id,
                        defaults={
                            "exam_date": date(2027, 1, 15 + idx * 2),
                            "start_time": time(9, 30),
                            "end_time": time(12, 30),
                        },
                    )
                    ExamEligibility.objects.get_or_create(
                        institution=inst,
                        exam_session=es,
                        student_user_id=stu_user.id,
                        course_id=course.id,
                        defaults={
                            "attendance_percent": Decimal("88.00"),
                            "fee_cleared": True,
                            "is_eligible": True,
                        },
                    )
                    ExamMarksEntry.objects.get_or_create(
                        institution=inst,
                        exam_session=es,
                        course_id=course.id,
                        student_user_id=stu_user.id,
                        defaults={
                            "internal_marks": Decimal("35.00"),
                            "external_marks": Decimal("52.00"),
                            "total_marks": Decimal("87.00"),
                            "credits": course.credits,
                            "grade": "A+",
                            "grade_point": Decimal("9.0"),
                            "passed": True,
                            "locked": True,
                        },
                    )
                HallTicket.objects.get_or_create(
                    institution=inst,
                    exam_session=es,
                    student_user_id=stu_user.id,
                    defaults={
                        "ticket_number": "HT-DEC26-001",
                        "room_code": "EX-201",
                        "seat_number": "A-12",
                    },
                )
                StudentSemesterResult.objects.get_or_create(
                    institution=inst,
                    exam_session=es,
                    student_user_id=stu_user.id,
                    defaults={
                        "total_credits": Decimal("14.0"),
                        "earned_credits": Decimal("14.0"),
                        "sgpa": Decimal("9.00"),
                        "cgpa": Decimal("9.00"),
                        "result_status": StudentSemesterResult.ResultStatus.PASS,
                        "published_at": timezone.now(),
                    },
                )

                # Finance
                fee_acct, _ = StudentFeeAccount.objects.get_or_create(
                    institution=inst,
                    account_ref=stu_user.email,
                    defaults={
                        "student_user_id": stu_user.id,
                        "total_billed": Decimal("75000.00"),
                        "total_paid": Decimal("50000.00"),
                        "balance_due": Decimal("25000.00"),
                    },
                )
                inv1, inv1_created = FeeInvoice.objects.get_or_create(
                    institution=inst,
                    invoice_number="INV-2026-001",
                    defaults={
                        "fee_account": fee_acct,
                        "student_user_id": stu_user.id,
                        "total_amount": Decimal("50000.00"),
                        "paid_amount": Decimal("50000.00"),
                        "due_date": date(2026, 8, 15),
                        "status": FeeInvoice.Status.PAID,
                    },
                )
                if inv1_created:
                    txn = PaymentTransaction.objects.create(
                        institution=inst,
                        invoice=inv1,
                        amount=Decimal("50000.00"),
                        gateway=PaymentTransaction.Gateway.OFFLINE,
                        gateway_payment_id="UPI-DEMO-001",
                        status=PaymentTransaction.Status.CAPTURED,
                        webhook_verified=True,
                        paid_at=timezone.now(),
                    )
                    FeeReceipt.objects.create(
                        institution=inst,
                        payment=txn,
                        invoice=inv1,
                        amount=Decimal("50000.00"),
                        receipt_number="RCPT-DEMO-001",
                    )
                FeeInvoice.objects.get_or_create(
                    institution=inst,
                    invoice_number="INV-2026-002",
                    defaults={
                        "fee_account": fee_acct,
                        "student_user_id": stu_user.id,
                        "total_amount": Decimal("25000.00"),
                        "paid_amount": Decimal("0.00"),
                        "due_date": date(2027, 1, 15),
                        "status": FeeInvoice.Status.ISSUED,
                    },
                )
                DepartmentBudget.objects.get_or_create(
                    institution=inst,
                    department_id=dept_cse.id,
                    fiscal_year="2026-27",
                    defaults={"allocated_amount": Decimal("1500000.00")},
                )

                # Campus Ops: Library, Hostel, Transport
                book1, _ = LibraryBook.objects.get_or_create(
                    institution=inst,
                    isbn="978-0131103627",
                    defaults={
                        "title": "Operating System Concepts",
                        "author": "Silberschatz",
                        "total_copies": 10,
                        "available_copies": 9,
                    },
                )
                LibraryBook.objects.get_or_create(
                    institution=inst,
                    isbn="978-0073523323",
                    defaults={
                        "title": "Database System Concepts",
                        "author": "Korth",
                        "total_copies": 8,
                        "available_copies": 8,
                    },
                )
                if not LibraryLoan.objects.filter(
                    institution=inst, borrower_user_id=stu_user.id
                ).exists():
                    LibraryLoan.objects.create(
                        institution=inst,
                        book=book1,
                        borrower_user_id=stu_user.id,
                        due_date=timezone.now().date() + timedelta(days=10),
                    )

                h_room, _ = HostelRoom.objects.get_or_create(
                    institution=inst,
                    hostel_name="Block A - Boys Hostel",
                    room_number="A-204",
                    defaults={"capacity": 2, "occupied_count": 1},
                )
                HostelAllocation.objects.get_or_create(
                    institution=inst,
                    room=h_room,
                    student_user_id=stu_user.id,
                )
                t_route, _ = TransportRoute.objects.get_or_create(
                    institution=inst,
                    route_code="RT-01",
                    defaults={
                        "name": "Route 1 - City Center Express",
                        "vehicle_number": "KA-01-F-1024",
                        "capacity": 45,
                        "occupied_seats": 1,
                    },
                )
                if not TransportPass.objects.filter(
                    institution=inst, student_user_id=stu_user.id
                ).exists():
                    TransportPass.objects.create(
                        institution=inst,
                        route=t_route,
                        student_user_id=stu_user.id,
                        valid_until=date(2027, 6, 30),
                    )

                # NAAC & Circulars
                cyc, _ = AccreditationCycle.objects.get_or_create(
                    institution=inst,
                    code="NAAC-2026",
                    defaults={
                        "framework": AccreditationCycle.Framework.NAAC,
                        "title": "NAAC Cycle 3 (2026-27)",
                        "status": AccreditationCycle.Status.IN_PROGRESS,
                    },
                )
                met, _ = AccreditationMetric.objects.get_or_create(
                    institution=inst,
                    cycle=cyc,
                    criterion_code="Criterion II",
                    defaults={
                        "title": "Teaching-Learning and Evaluation",
                        "target_value": Decimal("100"),
                        "achieved_value": Decimal("85"),
                    },
                )
                if not EvidenceItem.objects.filter(institution=inst, metric=met).exists():
                    EvidenceItem.objects.create(
                        institution=inst,
                        metric=met,
                        document_id=uuid.uuid4(),
                        title="Outcome-Based Education Attainment Report",
                        verified=True,
                    )
                if not Circular.objects.filter(institution=inst).exists():
                    Circular.objects.create(
                        institution=inst,
                        title="Academic Calendar & End-Semester Exam Registration Open",
                        body="Students may verify eligibility and register for Dec 2026 exams.",
                        category=Circular.Category.EXAM,
                        status=Circular.Status.PUBLISHED,
                        published_at=timezone.now(),
                    )

                # Admissions Pipeline
                adm_cyc, _ = AdmissionCycle.objects.get_or_create(
                    institution=inst,
                    code="ADM-2026",
                    defaults={
                        "name": "Academic Intake 2026-27",
                        "academic_year_id": ay.id,
                        "start_date": date(2026, 3, 1),
                        "end_date": date(2026, 8, 31),
                        "is_active": True,
                    },
                )
                SeatMatrix.objects.get_or_create(
                    institution=inst,
                    cycle=adm_cyc,
                    programme_id=prog.id,
                    category="GENERAL",
                    defaults={"total_seats": 60, "filled_seats": 18},
                )
                AdmissionEnquiry.objects.get_or_create(
                    institution=inst,
                    cycle=adm_cyc,
                    email="prospective@cms.edu",
                    defaults={
                        "programme_id": prog.id,
                        "applicant_name": "Ananya Deshpande",
                        "phone": "+91 9811112233",
                        "source": "WEBSITE",
                    },
                )
                adm_app, _ = AdmissionApplication.objects.get_or_create(
                    institution=inst,
                    application_number="APP-2026-001",
                    defaults={
                        "cycle": adm_cyc,
                        "programme_id": prog.id,
                        "applicant_name": "Rohan Kulkarni",
                        "email": "rohan.k@cms.edu",
                        "qualifying_score": Decimal("92.50"),
                        "entrance_score": Decimal("89.00"),
                        "status": AdmissionApplication.Status.VERIFIED,
                    },
                )
                EntranceExamScore.objects.get_or_create(
                    institution=inst,
                    application=adm_app,
                    defaults={
                        "exam_name": "KCET-2026",
                        "roll_number": "KC26091",
                        "score": Decimal("89.00"),
                        "exam_date": date(2026, 5, 20),
                    },
                )

                # HR Recruitment, Attendance, Payroll
                jp, _ = JobPosting.objects.get_or_create(
                    institution=inst,
                    code="JOB-CSE-01",
                    defaults={
                        "title": "Assistant Professor - AI & Systems",
                        "department": dept_cse,
                        "vacancies": 2,
                    },
                )
                JobApplication.objects.get_or_create(
                    institution=inst,
                    posting=jp,
                    candidate_email="dr.kiran@cms.edu",
                    defaults={"candidate_name": "Dr. Kiran Verma", "phone": "+91 9822001122"},
                )
                StaffAttendance.objects.get_or_create(
                    institution=inst,
                    employee=fac_emp,
                    attendance_date=timezone.now().date(),
                    defaults={"status": StaffAttendance.Status.PRESENT},
                )
                pr_run, _ = PayrollRun.objects.get_or_create(
                    institution=inst,
                    year=2026,
                    month=12,
                    defaults={
                        "total_gross": Decimal("85000.00"),
                        "total_net": Decimal("79500.00"),
                    },
                )
                Payslip.objects.get_or_create(
                    institution=inst,
                    payroll_run=pr_run,
                    employee=fac_emp,
                    defaults={
                        "basic_pay": Decimal("70000.00"),
                        "allowances": Decimal("15000.00"),
                        "deductions": Decimal("5500.00"),
                        "net_pay": Decimal("79500.00"),
                        "payable_days": Decimal("30.0"),
                    },
                )

                # Teaching Materials & Quizzes
                first_off = CourseOffering.objects.filter(institution=inst).first()
                if first_off is not None:
                    CourseMaterial.objects.get_or_create(
                        institution=inst,
                        course_offering_id=first_off.id,
                        title="Unit 1 Lecture Notes & Architecture Slides",
                        defaults={
                            "description": "Core notes and reference problems for Unit 1.",
                            "published_by_id": fac_user.id,
                        },
                    )
                    Quiz.objects.get_or_create(
                        institution=inst,
                        course_offering_id=first_off.id,
                        title="Unit 1 Diagnostic Quiz",
                        defaults={
                            "duration_minutes": 20,
                            "max_marks": Decimal("10.00"),
                            "questions": [
                                {
                                    "q": "Primary scheduler goal?",
                                    "options": ["Fairness", "Deadlock"],
                                }
                            ],
                        },
                    )

                # Campus Ops: Facilities, Bookings, Inventory, Visitors
                fac_hall, _ = Facility.objects.get_or_create(
                    institution=inst,
                    code="AUD-01",
                    defaults={
                        "campus_id": campus.id,
                        "name": "Main Auditorium",
                        "facility_type": "AUDITORIUM",
                        "capacity": 450,
                    },
                )
                if not FacilityBooking.objects.filter(institution=inst, facility=fac_hall).exists():
                    FacilityBooking.objects.create(
                        institution=inst,
                        facility=fac_hall,
                        booked_by_user_id=hod_user.id,
                        purpose="Annual Technical Symposium",
                        start_at=timezone.now() + timedelta(days=7),
                        end_at=timezone.now() + timedelta(days=7, hours=3),
                    )
                InventoryItem.objects.get_or_create(
                    institution=inst,
                    sku="LAB-SW-001",
                    defaults={
                        "name": "Cisco 24-Port Managed Switch",
                        "lab_name": "Networks Lab",
                        "quantity_on_hand": 12,
                        "reorder_level": 3,
                    },
                )
                if not VisitorLog.objects.filter(institution=inst).exists():
                    VisitorLog.objects.create(
                        institution=inst,
                        campus_id=campus.id,
                        visitor_name="N. Subramanian",
                        phone="+91 9844005566",
                        purpose="Industry Advisory Board Meet",
                        host_name="Dr. S. Raghavan",
                    )

                # Placement
                emp_rec, _ = Employer.objects.get_or_create(
                    institution=inst,
                    code="TECHCORP",
                    defaults={
                        "name": "TechCorp India Pvt Ltd",
                        "industry": "Software Engineering",
                        "contact_email": "campus@techcorp.example",
                    },
                )
                p_drive, _ = PlacementDrive.objects.get_or_create(
                    institution=inst,
                    employer=emp_rec,
                    title="Campus Drive 2027 - Software Engineer I",
                    defaults={
                        "min_cgpa": Decimal("7.50"),
                        "ctc_lpa": Decimal("12.50"),
                        "drive_date": date(2027, 2, 10),
                    },
                )
                d_app, _ = DriveApplication.objects.get_or_create(
                    institution=inst,
                    drive=p_drive,
                    student_user_id=stu_user.id,
                    defaults={"cgpa_snapshot": Decimal("9.00")},
                )
                PlacementOffer.objects.get_or_create(
                    institution=inst,
                    application=d_app,
                    defaults={
                        "role_title": "Graduate Software Engineer",
                        "ctc_lpa": Decimal("12.50"),
                        "joining_date": date(2027, 7, 1),
                    },
                )
                InternshipLog.objects.get_or_create(
                    institution=inst,
                    student_user_id=stu_user.id,
                    employer=emp_rec,
                    role_title="Backend Engineering Intern",
                    defaults={
                        "start_date": date(2026, 5, 15),
                        "end_date": date(2026, 7, 15),
                        "stipend_monthly": Decimal("35000.00"),
                        "completed": True,
                    },
                )

                # Research
                ResearchGrant.objects.get_or_create(
                    institution=inst,
                    grant_code="DST-AI-2026",
                    defaults={
                        "title": "Federated Academic Analytics Engine",
                        "funding_agency": "DST-SERB",
                        "principal_investigator_id": fac_user.id,
                        "sanctioned_amount": Decimal("2400000.00"),
                        "utilized_amount": Decimal("650000.00"),
                        "start_date": date(2026, 4, 1),
                        "end_date": date(2028, 3, 31),
                    },
                )
                Publication.objects.get_or_create(
                    institution=inst,
                    title="Multi-Tenant RLS Enforcement in Higher Education ERPs",
                    defaults={
                        "journal_or_conference": "IEEE Access",
                        "indexing": "SCOPUS",
                        "doi": "10.1109/ACCESS.2026.0001",
                        "publication_year": 2026,
                        "lead_author_id": fac_user.id,
                    },
                )
                PatentRecord.objects.get_or_create(
                    institution=inst,
                    application_number="IN202641009912",
                    defaults={
                        "title": "Automated Attendance Anomaly Detection Device",
                        "inventors": ["Dr. Ananya Rao", "Dr. S. Raghavan"],
                        "filing_date": date(2026, 9, 12),
                    },
                )
                PhdScholar.objects.get_or_create(
                    institution=inst,
                    registration_number="PHD-CSE-2024-07",
                    defaults={
                        "scholar_user_id": stu_user.id,
                        "supervisor_user_id": fac_user.id,
                        "research_topic": "Distributed PostgreSQL Tenant Isolation",
                    },
                )

                # Graduation & Alumni
                GraduationClearance.objects.get_or_create(
                    institution=inst,
                    student_user_id=stu_user.id,
                    defaults={"library_cleared": True, "lab_cleared": True},
                )
                convo, _ = ConvocationEvent.objects.get_or_create(
                    institution=inst,
                    code="CONVO-2026",
                    defaults={
                        "name": "18th Annual Convocation Ceremony",
                        "ceremony_date": date(2027, 6, 20),
                        "venue": "Main Auditorium",
                    },
                )
                DegreeCertificate.objects.get_or_create(
                    institution=inst,
                    certificate_number="DEG-2026-001",
                    defaults={
                        "student_user_id": stu_user.id,
                        "convocation": convo,
                        "verification_code": "VER-DEG-2026-001",
                        "programme_name": prog.name,
                        "cgpa": Decimal("9.00"),
                        "award_class": "First Class with Distinction",
                    },
                )
                alum, _ = AlumniProfile.objects.get_or_create(
                    institution=inst,
                    email="vikram.patel@alumni.cms.edu",
                    defaults={
                        "full_name": "Vikram Patel",
                        "graduation_year": 2021,
                        "programme_name": prog.name,
                        "current_company": "Google India",
                        "designation": "Staff Software Engineer",
                        "willing_to_mentor": True,
                    },
                )
                AlumniEvent.objects.get_or_create(
                    institution=inst,
                    title="Annual Alumni Homecoming & Tech Summit 2027",
                    defaults={"event_date": date(2027, 1, 30), "location": "Main Auditorium"},
                )
                AlumniMentorship.objects.get_or_create(
                    institution=inst,
                    alumni=alum,
                    student_user_id=stu_user.id,
                    topic="Distributed Systems & Career Prep",
                )
                AlumniDonation.objects.get_or_create(
                    institution=inst,
                    receipt_reference="DON-2026-001",
                    defaults={
                        "alumni": alum,
                        "amount": Decimal("100000.00"),
                        "purpose": "Merit Scholarship Endowment",
                    },
                )

                # Student Development
                MentoringLog.objects.get_or_create(
                    institution=inst,
                    mentor_user_id=fac_user.id,
                    student_user_id=stu_user.id,
                    meeting_date=date(2026, 11, 18),
                    defaults={
                        "summary": "Reviewed mid-sem performance and internship prep.",
                        "action_items": "Complete OS lab exercises and mock interview.",
                    },
                )
                CounsellingSession.objects.get_or_create(
                    institution=inst,
                    student_user_id=stu_user.id,
                    counsellor_user_id=hod_user.id,
                    topic="Career & Higher Studies Planning",
                    defaults={"scheduled_at": timezone.now() + timedelta(days=4)},
                )
                GrievanceTicket.objects.get_or_create(
                    institution=inst,
                    ticket_number="GRV-2026-001",
                    defaults={
                        "submitted_by_user_id": stu_user.id,
                        "category": "HOSTEL",
                        "subject": "Wi-Fi Repeater Maintenance in Block A",
                        "description": "Low signal strength on 2nd floor east wing.",
                    },
                )
                AntiRaggingIncident.objects.get_or_create(
                    institution=inst,
                    incident_number="AR-2026-001",
                    defaults={
                        "location": "Campus Bus Bay",
                        "incident_date": date(2026, 10, 5),
                        "description": "Routine anti-ragging committee patrol check cleared.",
                    },
                )
                StudentSurvey.objects.get_or_create(
                    institution=inst,
                    title="Odd Semester Teaching & Facility Feedback 2026",
                    defaults={"questions": ["Course clarity", "Lab availability"]},
                )
                WelfareApplication.objects.get_or_create(
                    institution=inst,
                    student_user_id=stu_user.id,
                    scheme_name="Merit-cum-Means Tuition Scholarship",
                    defaults={"amount_requested": Decimal("25000.00")},
                )

                # Finance & Communication & System Governance
                FeeHead.objects.get_or_create(
                    institution=inst,
                    code="TUI-01",
                    defaults={"name": "Semester Tuition Fee", "category": "TUITION"},
                )
                FeeStructure.objects.get_or_create(
                    institution=inst,
                    code="FS-BTECH-SEM5",
                    defaults={
                        "name": "B.Tech CSE Semester 5 Standard Structure",
                        "programme_id": prog.id,
                        "academic_year_id": ay.id,
                        "semester_number": 5,
                        "total_amount": Decimal("75000.00"),
                        "due_date": date(2027, 1, 15),
                        "line_items": [{"head": "TUI-01", "amount": 75000}],
                    },
                )
                CommunicationTemplate.objects.get_or_create(
                    institution=inst,
                    code="EXAM-REMINDER",
                    defaults={
                        "name": "Exam Registration Reminder",
                        "channel": "EMAIL",
                        "subject_template": "Reminder: {{exam_name}} Registration",
                        "body_template": "Please complete exam registration before {{deadline}}.",
                    },
                )
                ApprovalWorkflow.objects.get_or_create(
                    institution=inst,
                    code="WF-LEAVE-STD",
                    defaults={
                        "name": "Standard Leave & On-Duty Workflow",
                        "entity_type": "LEAVE",
                        "steps_config": [{"step_order": 1, "role_code": "HOD"}],
                    },
                )
                DpdpConsent.objects.get_or_create(
                    institution=inst,
                    subject_email=stu_user.email,
                    purpose="ACADEMIC_RECORDS_PROCESSING",
                    defaults={"user": stu_user, "granted": True},
                )
                DpdpDataRequest.objects.get_or_create(
                    institution=inst,
                    request_type="EXPORT",
                    subject_email=stu_user.email,
                    defaults={
                        "subject_user": stu_user,
                        "reason": "Annual personal data portability copy.",
                    },
                )

        self.stdout.write(self.style.SUCCESS("Seeded 12 demo portal users and cross-module data."))
