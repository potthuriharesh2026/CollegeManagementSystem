import type { DashboardAction } from "@/components/layout/DashboardShell";

export const MODULES = [
  "NAAC Overview",
  "Accreditation Cycle Configuration",
  "Criteria Management",
  "Criterion-wise Metrics",
  "Quantitative Metrics",
  "Qualitative Metrics",
  "Data Collection",
  "Evidence Management",
  "Document Repository",
  "Department-wise Evidence",
  "Faculty and Student Data",
  "Research and Publication Data",
  "Placement & Alumni Outcomes",
  "Student Surveys & Feedback",
  "Extension Activities",
  "Institutional Best Practices",
  "Institutional Distinctiveness",
  "SSR Preparation",
  "AQAR Preparation",
  "Data Validation",
  "Evidence Verification",
  "Reports and Analytics",
  "Submission Tracking",
  "Account Security & MFA",
  "Audit History",
];

export const ACTIONS: DashboardAction[] = [
  {
    id: "naac-cycle",
    label: "Configure Accreditation Cycle",
    method: "POST",
    endpoint: "/api/naac/cycles",
    modules: ["Accreditation Cycle Configuration"],
    fields: [
      { name: "name", label: "Cycle Name" },
      { name: "framework", label: "Accreditation Framework", defaultValue: "Institution-configured framework" },
    ],
    submitLabel: "Create Cycle",
  },
  {
    id: "naac-ev",
    label: "Add Evidence Record",
    method: "POST",
    endpoint: "/api/naac/evidence",
    modules: ["Evidence Management", "Data Collection", "Document Repository", "Department-wise Evidence"],
    fields: [
      { name: "cycle_id", label: "Accreditation Cycle" },
      { name: "criterion", label: "Criterion", type: "select", options: ["Criterion I", "Criterion II", "Criterion III", "Criterion IV", "Criterion V", "Criterion VI", "Criterion VII"] },
      { name: "title", label: "Evidence Title" },
    ],
    submitLabel: "Add Evidence",
  },
];

export const DASHBOARD_CONFIG = {
  title: "NAAC & IQAC Dashboard",
  role: "naac",
  apiBase: "/api/naac/dashboard",
  modules: MODULES,
  actions: ACTIONS,
};
