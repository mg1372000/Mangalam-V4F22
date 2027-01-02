export type WorkspaceId =
  | "production"
  | "hr"
  | "quality"
  | "administration"
  | "management";

export interface NavigationItem {
  label: string;
  path: string;
  description: string;
}

export interface WorkspaceDefinition {
  id: WorkspaceId;
  label: string;
  shortLabel: string;
  description: string;
  ownership: string;
  navigation: NavigationItem[];
  capabilities: string[];
}

export const workspaces: WorkspaceDefinition[] = [
  {
    id: "production",
    label: "Production",
    shortLabel: "PRO",
    description: "Shop-floor execution, electronic batch records and plant operations.",
    ownership:
      "Production owns batch execution and shop-floor records. Quality owns test results and quality disposition; Production can submit samples and view authorized outcomes.",
    navigation: [
      { label: "Overview", path: "", description: "Production work queue and operational overview." },
      { label: "Batch & e-BMR", path: "bmr", description: "Create, execute and review electronic batch manufacturing records." },
      { label: "Equipment & Operations", path: "equipment", description: "View production equipment and process-specific operations." },
      { label: "Shift Handover", path: "handover", description: "Record shift handovers and operational continuity." },
      { label: "Sample Dispatch", path: "samples", description: "Create and send process samples to the Quality workspace." },
      { label: "Raw Materials", path: "materials", description: "View production material requirements and usage." },
      { label: "BMR Archive", path: "archive", description: "Read released and archived batch records." },
      { label: "Production Reports", path: "reports", description: "View production and batch execution reports." }
    ],
    capabilities: [
      "Batch execution and e-BMR",
      "Reactor, Column and Flaker operations",
      "Shift handover",
      "Sample dispatch to Quality",
      "Production records and reports"
    ]
  },
  {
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
  },
  {
    id: "quality",
    label: "Quality Control",
    shortLabel: "QC",
    description: "Sample receipt, testing, quality decisions and specifications.",
    ownership:
      "Quality owns sample receipt, testing, result history, approval or rejection and specification control. Production can initiate a sample request but cannot change QC decisions.",
    navigation: [
      { label: "Overview", path: "", description: "QC queue and quality work overview." },
      { label: "Incoming Samples", path: "samples", description: "Receive and track samples submitted by Production and other sources." },
      { label: "Testing & Results", path: "testing", description: "Enter, review and preserve test results." },
      { label: "QC Approvals", path: "approvals", description: "Approve, reject or return results through controlled workflows." },
      { label: "Specifications", path: "specifications", description: "Manage approved test specifications and limits." },
      { label: "QC Reports", path: "reports", description: "Review QC history, trends and compliance reports." }
    ],
    capabilities: [
      "Sample receiving and identification",
      "Test execution and result history",
      "Approval, rejection and correction",
      "Specification and limit management",
      "QC reports and audit evidence"
    ]
  },
  {
    id: "administration",
    label: "Administration",
    shortLabel: "ADMIN",
    description: "Identity, access, configuration and platform governance.",
    ownership:
      "Administration configures platform access and shared policies. It does not own HR, Production or Quality business transactions.",
    navigation: [
      { label: "Overview", path: "", description: "Platform administration overview." },
      { label: "Users & Roles", path: "users", description: "Manage user identities, roles and account lifecycle." },
      { label: "Access Policies", path: "access", description: "Configure module and action permissions." },
      { label: "Master Configuration", path: "masters", description: "Manage approved shared platform configuration." },
      { label: "Workflow Configuration", path: "workflows", description: "Configure controlled workflow rules and approvals." },
      { label: "System Audit", path: "audit", description: "Review security and platform administration events." }
    ],
    capabilities: [
      "Users, roles and access policies",
      "Module availability and permissions",
      "Shared platform configuration",
      "Workflow policy administration",
      "Security and administration audit"
    ]
  },
  {
    id: "management",
    label: "Management",
    shortLabel: "MGT",
    description: "Authorized business oversight and consolidated reporting.",
    ownership:
      "Management views are read-only by default. Any corrective or approval action must open the owning department's workflow and obey that module's authorization.",
    navigation: [
      { label: "Overview", path: "", description: "Authorized company-wide management overview." },
      { label: "Company Performance", path: "performance", description: "View permitted business and operational indicators." },
      { label: "Cross-module Reports", path: "reports", description: "View consolidated reports from authorized modules." },
      { label: "Approval Oversight", path: "approvals", description: "Track approval status without bypassing module controls." }
    ],
    capabilities: [
      "Authorized company-wide KPIs",
      "Production, HR and Quality summaries",
      "Cross-module trend reports",
      "Approval status and escalation visibility"
    ]
  }
];

// Prototype-only access. Replace this list with the server-authorized workspace
// response before connecting the frontend to the live application.
export const demoGrantedWorkspaces: WorkspaceId[] = [
  "production",
  "hr",
  "quality",
  "management"
];

export function getWorkspace(id: string | undefined): WorkspaceDefinition | undefined {
  return workspaces.find((workspace) => workspace.id === id);
}

export function isDemoWorkspaceGranted(id: string | undefined): id is WorkspaceId {
  return Boolean(id && demoGrantedWorkspaces.includes(id as WorkspaceId));
}