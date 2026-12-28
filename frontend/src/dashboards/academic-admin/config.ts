import type { DashboardAction } from "@/components/layout/DashboardShell";

export const MODULES = [
  "Academic Overview",
  "Academic Year Management",
  "Course Management",
  "Branch Management",
  "Regulation Management",
  "Semester Management",
  "Subject Management",
  "Curriculum Management",
  "Credit Structure",
  "Department Academic Mapping",
  "Student Enrollment",
  "Student Academic Mapping",
  "Faculty Subject Assignment",
  "Class and Section Management",
  "Batch Management",
  "Elective Management",
  "Academic Calendar",
  "Academic Timetable Management",
  "Academic Progression",
  "Academic Requests",
  "Academic Notifications",
  "Academic Reports",
];

export const MODULE_ENDPOINTS: Record<string, string> = {
  "Batch Management": "/api/academic-admin/batches",
};

export const ACTIONS: DashboardAction[] = [
  {
    id: "aca-course",
    label: "Add Course / Branch",
    method: "POST",
    endpoint: "/api/academic-admin/courses",
    modules: ["Course Management", "Branch Management"],
    fields: [
      { name: "course", label: "Course" },
      { name: "branch", label: "Branch" },
      { name: "regulation", label: "Regulation" },
      { name: "duration_years", label: "Duration (years)", type: "number", defaultValue: "4" },
    ],
    submitLabel: "Add Course",
  },
  {
    id: "aca-subject",
    label: "Add Subject",
    method: "POST",
    endpoint: "/api/academic-admin/subjects",
    modules: ["Subject Management", "Curriculum Management", "Credit Structure"],
    fields: [
      { name: "code", label: "Subject Code" },
      { name: "name", label: "Subject Name" },
      { name: "credits", label: "Credits", type: "number", defaultValue: "3" },
      { name: "type", label: "Subject Type", type: "select", options: ["Theory", "Laboratory", "Elective", "Project"] },
      { name: "semester", label: "Semester", type: "number", defaultValue: "5" },
    ],
    submitLabel: "Add Subject",
  },
  {
    id: "aca-batch",
    label: "Create Batch",
    method: "POST",
    endpoint: "/api/academic-admin/batches",
    modules: ["Batch Management", "Class and Section Management"],
    fields: [
      { name: "name", label: "Batch Name" },
      { name: "course", label: "Course", defaultValue: "B.Tech" },
      { name: "branch", label: "Branch", defaultValue: "CSE" },
      { name: "semester", label: "Semester", type: "number", defaultValue: "5" },
      { name: "section", label: "Section", defaultValue: "A" },
      { name: "strength", label: "Student Strength", type: "number", defaultValue: "60" },
    ],
    submitLabel: "Create Batch",
  },
  {
    id: "aca-alloc",
    label: "Assign Faculty to Subject",
    method: "POST",
    endpoint: "/api/academic-admin/allocations",
    modules: ["Faculty Subject Assignment"],
    fields: [
      { name: "subject_code", label: "Subject Code" },
      { name: "faculty_id", label: "Faculty" },
      { name: "section", label: "Section", defaultValue: "A" },
      { name: "semester", label: "Semester", type: "number", defaultValue: "5" },
    ],
    submitLabel: "Assign Faculty",
  },
  {
    id: "aca-notice",
    label: "Publish Academic Notification",
    method: "POST",
    endpoint: "/api/academic-admin/notices",
    modules: ["Academic Notifications"],
    fields: [
      { name: "title", label: "Title" },
      { name: "message", label: "Message" },
    ],
    submitLabel: "Publish Notification",
  },
  {
    id: "aca-tt",
    label: "Add Timetable Slot (Refuses Clashes)",
    method: "POST",
    endpoint: "/api/academic-admin/timetable",
    modules: ["Academic Timetable Management"],
    fields: [
      { name: "day", label: "Day", type: "select", options: ["Mon", "Tue", "Wed", "Thu", "Fri"] },
      { name: "period", label: "Period", type: "select", options: ["08:00-09:00", "09:00-10:00", "10:00-11:00", "11:00-12:00", "13:00-14:00", "14:00-15:00", "15:00-16:00"] },
      { name: "subject_code", label: "Subject Code" },
      { name: "room", label: "Room" },
      { name: "faculty", label: "Faculty" },
      { name: "section", label: "Section", defaultValue: "A" },
    ],
    submitLabel: "Publish Timetable Slot",
  },
];

export const DASHBOARD_CONFIG = {
  title: "Academic Admin Dashboard",
  role: "academic_admin",
  apiBase: "/api/academic-admin/dashboard",
  modules: MODULES,
  moduleEndpoints: MODULE_ENDPOINTS,
  actions: ACTIONS,
};
