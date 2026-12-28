import type { DashboardAction } from "@/components/layout/DashboardShell";

export const MODULES = [
  "Parent Overview",
  "Linked Student / Children",
  "Student Profile Summary",
  "Academic Performance",
  "Attendance Monitoring",
  "Timetable",
  "Assignments Progress",
  "Examination Schedule",
  "Results and Marks",
  "Fee Status and Payments",
  "Transport Details",
  "Hostel Details",
  "Leave Requests and Status",
  "Notifications",
  "Communication and Enquiries",
  "Counselling & Mentoring",
  "Welfare & Grievances",
  "Alumni & Career Drives",
  "Account Security & MFA",
  "Reports",
];

export const MODULE_ENDPOINTS: Record<string, string> = {
  "Transport Details": "/api/parent/transport",
  "Hostel Details": "/api/parent/hostel",
};

export const ACTIONS: DashboardAction[] = [
  {
    id: "par-comm",
    label: "Send Enquiry",
    method: "POST",
    endpoint: "/api/parent/communications",
    modules: ["Communication and Enquiries"],
    fields: [
      { name: "student_id", label: "Linked Student", type: "select", options: ["USR-STU-1"] },
      { name: "subject", label: "Subject" },
      { name: "message", label: "Message" },
    ],
    submitLabel: "Send Enquiry",
  },
  {
    id: "par-ptm",
    label: "Request Parent-Teacher Meeting",
    method: "POST",
    endpoint: "/api/parent/ptm",
    modules: ["Communication and Enquiries"],
    fields: [
      { name: "student_id", label: "Linked Student", type: "select", options: ["USR-STU-1"] },
      { name: "preferred_date", label: "Preferred Date", type: "date" },
      { name: "topic", label: "Topic" },
    ],
    submitLabel: "Request Meeting",
  },
];

export const DASHBOARD_CONFIG = {
  title: "Parent Dashboard",
  role: "parent",
  apiBase: "/api/parent/children",
  modules: MODULES,
  moduleEndpoints: MODULE_ENDPOINTS,
  actions: ACTIONS,
};
