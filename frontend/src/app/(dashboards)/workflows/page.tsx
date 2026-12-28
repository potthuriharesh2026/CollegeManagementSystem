import DashboardShell, { DashboardAction } from "@/components/layout/DashboardShell";

const MODULES = [
  "21-Module Catalog (A-U)",
  "Lifecycle & Operations (A-L)",
  "Activities: Sports, NCC, NSS, Cultural, Clubs, Health (P-U)",
  "Shared Event Bus (EVENTS)",
];

const MODULE_ENDPOINTS: Record<string, string> = {
  "21-Module Catalog (A-U)": "/api/workflows/catalog",
  "Lifecycle & Operations (A-L)": "/api/workflows/lifecycle",
  "Activities: Sports, NCC, NSS, Cultural, Clubs, Health (P-U)": "/api/workflows/activities",
  "Shared Event Bus (EVENTS)": "/api/workflows/events",
};

const ACTIONS: DashboardAction[] = [
  {
    id: "wf-adm",
    label: "A. Submit Admission Application",
    method: "POST",
    endpoint: "/api/workflows/admissions",
    fields: [
      { name: "applicant_name", label: "Applicant Name", defaultValue: "Arjun Nair" },
      { name: "email", label: "Email", defaultValue: "arjun.n@example.com" },
      { name: "course", label: "Course", defaultValue: "B.Tech" },
      { name: "branch", label: "Branch", defaultValue: "CSE" },
      { name: "fee_status", label: "Fee Status", type: "select", options: ["Paid", "Pending"] },
    ],
    submitLabel: "Create Application",
  },
  {
    id: "wf-act-reg",
    label: "P-U. Register for Activity (Sports / NCC / NSS / Cultural / Clubs / Health)",
    method: "POST",
    endpoint: "/api/workflows/activities/register",
    fields: [
      { name: "domain_code", label: "Module (P-U)", type: "select", options: ["P", "Q", "R", "S", "T", "U"] },
      { name: "student_id", label: "Student ID", defaultValue: "USR-STU-1" },
      { name: "title", label: "Activity / Event Title", defaultValue: "Annual Campus Event" },
    ],
    submitLabel: "Register Activity",
  },
];

export default function WorkflowsPage() {
  return (
    <DashboardShell
      title="21-Module Flow & Activities"
      role="shared"
      apiBase="/api/workflows/catalog"
      modules={MODULES}
      moduleEndpoints={MODULE_ENDPOINTS}
      actions={ACTIONS}
    />
  );
}
