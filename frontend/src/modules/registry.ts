import { administrationWorkspace } from "./administration";
import { hrWorkspace } from "./hr";
import { managementWorkspace } from "./management";
import { productionWorkspace } from "./production";
import { qualityWorkspace } from "./quality";
import type { WorkspaceDefinition, WorkspaceId } from "./types";

export type { NavigationItem, WorkspaceDefinition, WorkspaceId } from "./types";

// Central catalogue only: each department's routes and responsibilities live
// in that module's own folder. Keep domain screens and business rules there too.
export const workspaces: WorkspaceDefinition[] = [
  productionWorkspace,
  hrWorkspace,
  qualityWorkspace,
  administrationWorkspace,
  managementWorkspace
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