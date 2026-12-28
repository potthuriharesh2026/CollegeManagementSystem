import type { DashboardAction } from "@/components/layout/DashboardShell";

export const MODULES = [
  "Dashboard Overview",
  "Institution Profile",
  "Academic Institution Setup",
  "Department Management",
  "Administrative Department Setup",
  "Non-Administrative Department Setup",
  "Course and Branch Setup",
  "Academic Year Configuration",
  "User Management",
  "Staff Account Creation",
  "Student Account Creation",
  "Role and Permission Management",
  "Department Staff Assignment",
  "System Configuration",
  "Global Notifications Configuration",
  "Audit Logs",
  "System Health and Monitoring",
  "Integration Management",
  "Security Management",
  "System Governance & Compliance",
  "Reports and System Analytics",
];

export const ACTIONS: DashboardAction[] = [
  {
    id: "sa-inst",
    label: "Update Institution Profile",
    method: "PATCH",
    endpoint: "/api/super-admin/institution",
    modules: ["Institution Profile", "Academic Institution Setup", "Academic Year Configuration", "System Configuration"],
    fields: [
      { name: "name", label: "Institution Name", required: false },
      { name: "code", label: "Institution Code", required: false },
      { name: "academic_year", label: "Academic Year", required: false },
      { name: "semester", label: "Active Semester", required: false },
      { name: "affiliation", label: "Affiliated University", required: false },
      { name: "address", label: "Campus Address", required: false },
    ],
    submitLabel: "Save Institution Profile",
  },
  {
    id: "sa-dept",
    label: "Create Department",
    method: "POST",
    endpoint: "/api/super-admin/departments",
    modules: ["Department Management", "Administrative Department Setup", "Non-Administrative Department Setup"],
    fields: [
      { name: "code", label: "Department Code" },
      { name: "name", label: "Department Name" },
      { name: "category", label: "Category", type: "select", options: ["Academic", "Administrative", "Non-Administrative"] },
      { name: "head", label: "Department Head", required: false },
    ],
    submitLabel: "Create Department",
  },
  {
    id: "sa-staff",
    label: "Create Staff Account",
    method: "POST",
    endpoint: "/api/super-admin/users",
    modules: ["Staff Account Creation", "User Management"],
    fields: [
      { name: "email", label: "Official Email" },
      { name: "name", label: "Full Name" },
      { name: "role", label: "Role", type: "select", options: ["faculty", "hod", "academic_admin", "exam_controller", "accountant", "library", "naac", "non_teaching_staff", "principal", "parent"] },
      { name: "department_id", label: "Department", type: "select", options: ["DEPT-CSE", "DEPT-ECE", "DEPT-ADM", "DEPT-LIB", "DEPT-TRN", "DEPT-HST"] },
    ],
    submitLabel: "Create Staff Account",
  },
  {
    id: "sa-student",
    label: "Create Student Account",
    method: "POST",
    endpoint: "/api/super-admin/users",
    modules: ["Student Account Creation"],
    fields: [
      { name: "email", label: "Official Email" },
      { name: "name", label: "Student Full Name" },
      { name: "role", label: "Role", type: "select", options: ["student"] },
      { name: "department_id", label: "Department", type: "select", options: ["DEPT-CSE", "DEPT-ECE"] },
    ],
    submitLabel: "Create Student Account",
  },
];

export const DASHBOARD_CONFIG = {
  title: "Super Admin Dashboard",
  role: "super_admin",
  apiBase: "/api/super-admin/dashboard",
  modules: MODULES,
  actions: ACTIONS,
};
