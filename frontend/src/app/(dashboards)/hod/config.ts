import type { DashboardAction } from "@/components/layout/DashboardShell";

export const MODULES = [
  "HOD Overview",
  "Department Profile",
  "Department Faculty",
  "Department Students",
  "Subject Allocation",
  "Class and Section Management",
  "Faculty Workload",
  "Department Timetable",
  "Attendance Monitoring",
  "Attendance Reports",
  "Assignment and Assessment Monitoring",
  "Internal Marks Monitoring",
  "Examination Readiness",
  "Student Academic Performance",
  "Backlog Monitoring",
  "Student Mentoring",
  "Faculty Leave and Requests",
  "Department Events",
  "Department Resources",
  "Laboratories",
  "Department Inventory",
  "Research & Grants",
  "HR & Recruitment",
  "Student Requests",
  "NAAC Data and Evidence",
  "Account Security & MFA",
  "Department Reports",
  "Department Notifications",
];

export const ACTIONS: DashboardAction[] = [
  {
    id: "hod-announce",
    label: "Publish Department Notification",
    method: "POST",
    endpoint: "/api/hod/announcements",
    modules: ["Department Notifications", "Department Events"],
    fields: [
      { name: "title", label: "Title" },
      { name: "message", label: "Message" },
    ],
    submitLabel: "Publish Notification",
  },
];

export const DASHBOARD_CONFIG = {
  title: "HOD Dashboard",
  role: "hod",
  apiBase: "/api/hod/dashboard",
  modules: MODULES,
  actions: ACTIONS,
};
