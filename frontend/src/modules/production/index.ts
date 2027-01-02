import type { WorkspaceDefinition } from "../types";

export const productionWorkspace: WorkspaceDefinition = {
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
};