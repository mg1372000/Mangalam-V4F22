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