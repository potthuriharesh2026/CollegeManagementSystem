import type { DashboardAction } from "@/components/layout/DashboardShell";

export const MODULES = [
  "Principal Overview",
  "Institutional Performance",
  "Department Performance",
  "Academic Performance",
  "Student Performance",
  "Faculty Performance",
  "Examination Performance",
  "Financial Overview",
  "Attendance Overview",
  "Admissions Overview",
  "Hostel and Transport Overview",
  "Infrastructure Overview",
  "Approvals and Escalations",
  "Institutional Circulars",
  "Policy and Compliance",
  "Institutional Events",
  "Reports and Analytics",
  "NAAC / Accreditation Overview",
  "HR & Recruitment",
  "Placement Governance",
  "Research & Innovation",
  "Alumni & Donations",
  "Student Welfare & Anti-Ragging",
  "Account Security & MFA",
  "Audit and Activity Monitoring",
];

export const ACTIONS: DashboardAction[] = [
  {
    id: "pri-circular",
    label: "Publish Institutional Circular",
    method: "POST",
    endpoint: "/api/principal/circulars",
    modules: ["Institutional Circulars", "Institutional Events", "Policy and Compliance"],
    fields: [
      { name: "title", label: "Circular Title" },
      { name: "message", label: "Circular Message" },
    ],
    submitLabel: "Publish Circular",
  },
  {
    id: "pri-results",
    label: "Approve and Publish Results",
    method: "POST",
    endpoint: "/api/principal/results/publish",
    modules: ["Academic Performance", "Examination Performance", "Approvals and Escalations"],
    fields: [],
    submitLabel: "Approve & Publish Results",
  },
];

export const DASHBOARD_CONFIG = {
  title: "Principal Dashboard",
  role: "principal",
  apiBase: "/api/principal/dashboard",
  modules: MODULES,
  actions: ACTIONS,
};
