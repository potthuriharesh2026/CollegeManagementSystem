import type { DashboardAction } from "@/components/layout/DashboardShell";

export const MODULES = [
  "Financial Overview",
  "Fee Structure Management",
  "Student Fee Accounts",
  "Tuition Fees",
  "Admission Fees",
  "Examination Fees",
  "Transport Fees",
  "Hostel Fees",
  "Library Fines",
  "Certificate Fees",
  "Payment Collection",
  "Online Payment Verification",
  "Offline Payment Recording",
  "Payment Gateway Transactions",
  "Receipts",
  "Outstanding Dues",
  "Fee Concessions",
  "Scholarships and Financial Adjustments",
  "Refund Management",
  "Reconciliation",
  "Journals & Reconciliation",
  "Payroll",
  "Staff Salary Management",
  "Expenses",
  "Budget Management",
  "Vendor Payments",
  "Account Security & MFA",
  "Financial Reports",
  "Financial Audit Logs",
];

export const MODULE_ENDPOINTS: Record<string, string> = {
  "Fee Structure Management": "/api/accountant/fee-structure",
};

export const ACTIONS: DashboardAction[] = [
  {
    id: "acc-feestruct",
    label: "Update Fee Structure",
    method: "PATCH",
    endpoint: "/api/accountant/fee-structure",
    modules: ["Fee Structure Management"],
    fields: [
      { name: "tuition_fee", label: "Tuition Fee per Semester (₹)", type: "number", required: false },
      { name: "admission_fee", label: "Admission Fee (₹)", type: "number", required: false },
      { name: "examination_theory_fee", label: "Exam Theory Fee per Subject (₹)", type: "number", required: false },
      { name: "examination_practical_fee", label: "Exam Practical Fee per Subject (₹)", type: "number", required: false },
      { name: "transport_fee", label: "Transport Fee (₹)", type: "number", required: false },
      { name: "hostel_fee", label: "Hostel Fee (₹)", type: "number", required: false },
      { name: "library_fine_per_day", label: "Library Fine per Day (₹)", type: "number", required: false },
      { name: "late_fee", label: "Late Fee (₹)", type: "number", required: false },
      { name: "gateway_name", label: "Payment Gateway Name", required: false },
      { name: "allow_partial_default", label: "Allow Partial Payment by Default", type: "select", options: ["true", "false"], required: false },
    ],
    submitLabel: "Save Fee Structure",
  },
  {
    id: "acc-verify",
    label: "Verify Student Payment",
    method: "POST",
    endpoint: "/api/accountant/fees/verify",
    modules: ["Payment Collection", "Online Payment Verification", "Offline Payment Recording"],
    fields: [{ name: "fee_id", label: "Fee Account ID" }],
    submitLabel: "Verify Payment",
  },
  {
    id: "acc-reverse",
    label: "Record Payment Reversal",
    method: "POST",
    endpoint: "/api/accountant/payments/reverse",
    modules: ["Reconciliation", "Refund Management", "Payment Collection"],
    fields: [
      { name: "fee_id", label: "Fee Account ID" },
      { name: "amount", label: "Amount to Reverse (₹)", type: "number" },
      { name: "reason", label: "Reversal Reason" },
    ],
    submitLabel: "Record Reversal",
  },
  {
    id: "acc-expense",
    label: "Record Institutional Expense",
    method: "POST",
    endpoint: "/api/accountant/expenses",
    modules: ["Expenses", "Vendor Payments"],
    fields: [
      { name: "category", label: "Category", type: "select", options: ["Laboratory", "Maintenance", "Administration", "Transport", "Hostel", "Library"] },
      { name: "title", label: "Expense Title" },
      { name: "amount", label: "Amount (₹)", type: "number", defaultValue: "15000" },
    ],
    submitLabel: "Record Expense",
  },
];

export const DASHBOARD_CONFIG = {
  title: "Accountant Dashboard",
  role: "accountant",
  apiBase: "/api/accountant/dashboard",
  modules: MODULES,
  moduleEndpoints: MODULE_ENDPOINTS,
  actions: ACTIONS,
};
