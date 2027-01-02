import type { WorkspaceDefinition } from "../types";

export const managementWorkspace: WorkspaceDefinition = {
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
};