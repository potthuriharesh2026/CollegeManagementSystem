import type { DashboardAction } from "@/components/layout/DashboardShell";

export const MODULES = [
  "Overview",
  "My Profile",
  "Academic Management",
  "Study Materials & Quizzes",
  "Attendance Management",
  "Timetable",
  "Assignments and Submissions",
  "Examination Management",
  "Results and Marks",
  "Fees and Payments",
  "Placements & Internships",
  "Student Welfare & Grievances",
  "Graduation & Alumni",
  "Transport Management",
  "Hostel Management",
  "Library Management",
  "Certificates and Documents",
  "Leave Management",
  "Requests and Complaints",
  "Notifications",
  "Settings",
];

export const MODULE_ENDPOINTS: Record<string, string> = {
  Overview: "/api/student/overview",
  "My Profile": "/api/student/profile",
  "Academic Management": "/api/student/academics",
  "Attendance Management": "/api/student/attendance",
  "Assignments and Submissions": "/api/student/assignments",
  Timetable: "/api/student/timetable",
  "Examination Management": "/api/student/exams",
  "Results and Marks": "/api/student/results",
  "Fees and Payments": "/api/student/fees",
  "Transport Management": "/api/student/transport",
  "Hostel Management": "/api/student/hostel",
  "Library Management": "/api/student/library",
  "Certificates and Documents": "/api/student/certificates",
  "Leave Management": "/api/student/leaves",
  "Requests and Complaints": "/api/student/requests",
  Notifications: "/api/student/notifications",
  Settings: "/api/student/settings",
};

export const ACTIONS: DashboardAction[] = [
  {
    id: "stu-cert",
    label: "Request Certificate",
    method: "POST",
    endpoint: "/api/student/certificates",
    modules: ["Certificates and Documents"],
    fields: [
      { name: "type", label: "Certificate Type", type: "select", options: ["Bonafide Certificate", "Conduct Certificate", "Transfer Certificate"] },
      { name: "purpose", label: "Purpose" },
    ],
    submitLabel: "Submit Request",
  },
  {
    id: "stu-leave",
    label: "Apply for Leave",
    method: "POST",
    endpoint: "/api/student/leaves",
    modules: ["Leave Management"],
    fields: [
      { name: "from_date", label: "From Date", type: "date" },
      { name: "to_date", label: "To Date", type: "date" },
      { name: "reason", label: "Reason" },
    ],
    submitLabel: "Submit Leave Request",
  },
  {
    id: "stu-req",
    label: "Submit Request / Complaint",
    method: "POST",
    endpoint: "/api/student/requests",
    modules: ["Requests and Complaints"],
    fields: [
      { name: "category", label: "Category", type: "select", options: ["Academic", "Examination", "Fees", "Hostel", "Transport", "Library", "General"] },
      { name: "description", label: "Description" },
    ],
    submitLabel: "Submit Request",
  },
];

export const DASHBOARD_CONFIG = {
  title: "Student Dashboard",
  role: "student",
  apiBase: "/api/student/overview",
  modules: MODULES,
  moduleEndpoints: MODULE_ENDPOINTS,
  actions: ACTIONS,
};
