import type { WorkspaceDefinition } from "../types";

export const qualityWorkspace: WorkspaceDefinition = {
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
};