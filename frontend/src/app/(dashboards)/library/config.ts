import type { DashboardAction } from "@/components/layout/DashboardShell";

export const MODULES = [
  "Library Overview",
  "Book Catalogue",
  "Book Management",
  "Book Categories",
  "Authors and Publishers",
  "Book Copies and Accession",
  "Inventory Management",
  "Book Issue",
  "Book Return",
  "Renewals",
  "Reservations",
  "Student Library Accounts",
  "Faculty Library Accounts",
  "Fine Management",
  "Lost and Damaged Books",
  "Digital Library",
  "E-Resources",
  "Procurement",
  "Library Announcements",
  "No-Dues Management",
  "Campus Facilities & Bookings",
  "Account Security & MFA",
  "Library Reports",
];

export const ACTIONS: DashboardAction[] = [
  {
    id: "lib-book",
    label: "Add Book to Catalogue",
    method: "POST",
    endpoint: "/api/library/books",
    modules: ["Book Management", "Book Catalogue", "Book Copies and Accession", "Procurement"],
    fields: [
      { name: "isbn", label: "ISBN" },
      { name: "title", label: "Book Title" },
      { name: "author", label: "Author" },
      { name: "category", label: "Category", defaultValue: "General" },
      { name: "total_copies", label: "Number of Copies", type: "number", defaultValue: "1" },
    ],
    submitLabel: "Add Book",
  },
  {
    id: "lib-issue",
    label: "Issue Book",
    method: "POST",
    endpoint: "/api/library/issue",
    modules: ["Book Issue"],
    fields: [
      { name: "book_id", label: "Book" },
      { name: "member_id", label: "Member" },
      { name: "due_date", label: "Due Date", type: "date" },
    ],
    submitLabel: "Issue Copy",
  },
  {
    id: "lib-fine",
    label: "Assess Library Fine",
    method: "POST",
    endpoint: "/api/library/fines",
    modules: ["Fine Management", "Lost and Damaged Books"],
    fields: [
      { name: "student_id", label: "Student" },
      { name: "book_title", label: "Book Title" },
      { name: "amount", label: "Fine Amount (₹)", type: "number" },
      { name: "fine_type", label: "Fine Type", type: "select", options: ["Late Return", "Lost Book", "Damaged Book"] },
    ],
    submitLabel: "Assess Fine",
  },
];

export const DASHBOARD_CONFIG = {
  title: "Library Dashboard",
  role: "library",
  apiBase: "/api/library/dashboard",
  modules: MODULES,
  actions: ACTIONS,
};
