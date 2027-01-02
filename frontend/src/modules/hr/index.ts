import type { WorkspaceDefinition } from "../types";

export const hrWorkspace: WorkspaceDefinition = {
  id: "hr",
  label: "Human Resources",
  shortLabel: "HR",
  description: "Employee lifecycle, attendance, workforce services and payroll.",
  ownership:
    "HR owns employee master data, attendance, leave, training, overtime and payroll. Other workspaces receive only the employee information or eligibility result they are authorized to use.",
  navigation: [
    { label: "Overview", path: "", description: "HR work queue and workforce overview." },
    { label: "Employee Directory", path: "employees", description: "Maintain employee records and employment history." },
    { label: "Organization Structure", path: "organization", description: "Manage departments, reporting lines and positions." },
    { label: "Shift & Roster", path: "rosters", description: "Plan shifts, duties and workforce rosters." },
    { label: "Attendance", path: "attendance", description: "Review attendance and attendance corrections." },
    { label: "Leave Management", path: "leave", description: "Manage leave applications, balances and approvals." },
    { label: "Training", path: "training", description: "Manage induction, assignments and competency records." },
    { label: "Overtime", path: "overtime", description: "Manage the established overtime request and approval workflow." },
    { label: "Payroll", path: "payroll", description: "Manage payroll processing and statutory records." },
    { label: "HR Reports", path: "reports", description: "View workforce and HR compliance reports." }
  ],
  capabilities: [
    "Employee records and history",
    "Department, shift and roster management",
    "Attendance, leave and overtime",
    "Induction, training and competency",
    "Payroll and HR compliance reports"
  ]
};