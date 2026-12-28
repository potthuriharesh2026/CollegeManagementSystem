import type { DashboardAction } from "@/components/layout/DashboardShell";

export const MODULES = [
  "Faculty Overview",
  "My Profile",
  "My Departments and Subjects",
  "Assigned Classes",
  "My Students",
  "Subject Management",
  "Class Timetable",
  "Attendance Management",
  "Assignment Management",
  "Study Materials",
  "Lesson Plans",
  "Course Progress",
  "Internal Assessment",
  "Practical and Lab Marks",
  "Attendance Correction Requests",
  "Research & Publications",
  "Student Mentoring",
  "Student Requests",
  "Faculty Leave",
  "Examination Duties",
  "NAAC Reports and Evidence",
  "Account Security & MFA",
  "Reports",
  "Notifications",
  "Settings",
];

export const ACTIONS: DashboardAction[] = [
  {
    id: "fac-asn",
    label: "Create Assignment",
    method: "POST",
    endpoint: "/api/faculty/assignments",
    modules: ["Assignment Management", "Study Materials"],
    fields: [
      { name: "subject_code", label: "Assigned Subject", type: "select", options: ["CS501", "CS502", "CS503", "CS504"] },
      { name: "title", label: "Assignment Title" },
      { name: "due_date", label: "Due Date", type: "date" },
      { name: "max_marks", label: "Maximum Marks", type: "number", defaultValue: "20" },
    ],
    submitLabel: "Publish Assignment",
  },
  {
    id: "fac-marks",
    label: "Enter Internal Marks",
    method: "POST",
    endpoint: "/api/faculty/marks",
    modules: ["Internal Assessment", "Practical and Lab Marks"],
    fields: [
      { name: "student_id", label: "Student" },
      { name: "subject_code", label: "Assigned Subject", type: "select", options: ["CS501", "CS502", "CS503", "CS504"] },
      { name: "exam", label: "Assessment" },
      { name: "marks", label: "Marks Awarded", type: "number" },
      { name: "max_marks", label: "Maximum Marks", type: "number", defaultValue: "30" },
    ],
    submitLabel: "Save Internal Marks",
  },
];

export const DASHBOARD_CONFIG = {
  title: "Faculty Dashboard",
  role: "faculty",
  apiBase: "/api/faculty/dashboard",
  modules: MODULES,
  actions: ACTIONS,
};
