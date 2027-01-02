import type { WorkspaceDefinition } from "../types";

export const administrationWorkspace: WorkspaceDefinition = {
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
};