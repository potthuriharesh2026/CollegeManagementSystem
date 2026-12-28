/**
 * Central role configuration used by login redirects, dashboard routing and
 * layout labels. The backend remains the authority for access control.
 */

export const ROLE_ROUTES: Record<string, string> = {
  student: "/student",
  faculty: "/faculty",
  hod: "/hod",
  academic_admin: "/academic-admin",
  principal: "/principal",
  parent: "/parent",
  naac: "/naac",
  library: "/library",
  super_admin: "/super-admin",
  non_teaching_staff: "/non-teaching",
  exam_controller: "/exam-controller",
  accountant: "/accountant",
};

export const ROLE_LABELS: Record<string, string> = {
  student: "Student",
  faculty: "Faculty",
  hod: "Head of Department",
  academic_admin: "Academic Admin",
  principal: "Principal",
  parent: "Parent",
  naac: "NAAC / IQAC",
  library: "Library",
  super_admin: "Super Admin",
  non_teaching_staff: "Non-Teaching Staff",
  exam_controller: "Examination Controller",
  accountant: "Accountant",
  shared: "Institutional Workflows",
};

export function dashboardPathForRole(role: string | undefined | null): string {
  if (!role) return "/login";
  return ROLE_ROUTES[role] || "/login";
}

export function roleLabel(role: string): string {
  return ROLE_LABELS[role] || role.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}
