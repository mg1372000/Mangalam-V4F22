import {
  Activity,
  ArrowUpRight,
  Building2,
  Factory,
  FlaskConical,
  Home,
  LayoutDashboard,
  LockKeyhole,
  ShieldCheck,
  Users
} from "lucide-react";
import {
  BrowserRouter,
  Link,
  Navigate,
  NavLink,
  Route,
  Routes,
  useLocation,
  useParams
} from "react-router";
import type { LucideIcon } from "lucide-react";
import {
  demoGrantedWorkspaces,
  getWorkspace,
  isDemoWorkspaceGranted,
  workspaces
} from "./modules/registry";
import type { WorkspaceDefinition, WorkspaceId } from "./modules/registry";
import { TrainingWorkspace } from "./modules/hr/TrainingWorkspace";

const workspaceIcons: Record<WorkspaceId, LucideIcon> = {
  production: Factory,
  hr: Users,
  quality: FlaskConical,
  administration: ShieldCheck,
  management: Building2
};

function WorkspaceIcon({ id, size = 24 }: { id: WorkspaceId; size?: number }) {
  const Icon = workspaceIcons[id];
  return <Icon size={size} strokeWidth={1.8} aria-hidden="true" />;
}

export default function App() {
  return (
    <BrowserRouter>
      <div className="app-root">
        <AppHeader />
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/workspace/:workspaceId/*" element={<WorkspaceRoute />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
        <footer className="app-footer">
          Mangalam Enterprise Workspace Preview
          <span>Independent module experience · Demo data only</span>
        </footer>
      </div>
    </BrowserRouter>
  );
}

function AppHeader() {
  const location = useLocation();
  const inWorkspace = location.pathname.startsWith("/workspace/");

  return (
    <header className="app-header">
      <Link className="brand-lockup" to="/" aria-label="Mangalam home">
        <span className="brand-mark">M</span>
        <span className="brand-copy">
          <strong>MANGALAM</strong>
          <small>ENTERPRISE PLATFORM</small>
        </span>
      </Link>

      <div className="header-actions">
        <span className="prototype-badge">PREVIEW ENVIRONMENT</span>
        {inWorkspace && (
          <Link className="header-home-link" to="/">
            <Home size={16} aria-hidden="true" />
            All workspaces
          </Link>
        )}
        <div className="profile-chip">
          <span className="profile-avatar">AM</span>
          <span>
            <strong>Area Manager</strong>
            <small>Multi-workspace demo</small>
          </span>
        </div>
      </div>
    </header>
  );
}

function HomePage() {
  const visibleWorkspaces = workspaces.filter((workspace) =>
    demoGrantedWorkspaces.includes(workspace.id)
  );

  return (
    <main className="home-layout">
      <section className="home-intro">
        <div className="eyebrow">YOUR MANGALAM WORKSPACE</div>
        <h1>One platform. Clear workspaces.</h1>
        <p>
          Open the department workspace you are authorized to use. Each
          workspace has its own navigation, records and business workflows.
        </p>
        <div className="home-meta">
          <span className="meta-dot" />
          <span>Example access profile: multi-workspace manager</span>
          <span className="meta-separator">•</span>
          <span>{visibleWorkspaces.length} demo workspaces available</span>
        </div>
      </section>

      <section className="workspace-section" aria-labelledby="workspace-heading">
        <div className="section-heading">
          <div>
            <div className="eyebrow">DEPARTMENTAL AREAS</div>
            <h2 id="workspace-heading">Your workspaces</h2>
          </div>
          <span className="section-note">Each workspace stays independent</span>
        </div>

        <div className="workspace-grid">
          {visibleWorkspaces.map((workspace) => (
            <Link
              className="workspace-card"
              to={"/workspace/" + workspace.id}
              key={workspace.id}
            >
              <div className="workspace-card-top">
                <span className={"workspace-icon " + workspace.id}>
                  <WorkspaceIcon id={workspace.id} size={25} />
                </span>
                <ArrowUpRight className="card-arrow" size={19} aria-hidden="true" />
              </div>
              <div className="workspace-card-body">
                <div className="workspace-short-label">{workspace.shortLabel}</div>
                <h3>{workspace.label}</h3>
                <p>{workspace.description}</p>
              </div>
              <div className="workspace-card-footer">
                <span>Open workspace</span>
                <span className="access-indicator">Demo access</span>
              </div>
            </Link>
          ))}
        </div>
      </section>

      <section className="home-principles">
        <div className="principle-icon"><LockKeyhole size={20} aria-hidden="true" /></div>
        <div>
          <h2>Access follows responsibility</h2>
          <p>
            A person with Production access does not automatically receive HR
            or Quality access. The live application must load the user's
            authorized workspaces from the server and enforce every action
            again in the backend.
          </p>
        </div>
      </section>

      <div className="home-footnote">
        <Activity size={15} aria-hidden="true" />
        This is a UI prototype. No live Mangalam records, API calls or user
        permissions are connected.
      </div>
    </main>
  );
}

function WorkspaceRoute() {
  const { workspaceId } = useParams();
  const location = useLocation();

  if (!isDemoWorkspaceGranted(workspaceId)) {
    return <AccessNotice />;
  }

  const workspace = getWorkspace(workspaceId);
  if (!workspace) {
    return <Navigate to="/" replace />;
  }

  const pathParts = location.pathname.split("/").filter(Boolean);
  const activePath = pathParts.slice(2).join("/");
  const activeItem = workspace.navigation.find((item) => item.path === activePath);

  if (!activeItem) {
    return <Navigate to={"/workspace/" + workspace.id} replace />;
  }

  return <WorkspaceShell workspace={workspace} activePath={activePath} />;
}

function AccessNotice() {
  return (
    <main className="access-layout">
      <div className="access-card">
        <span className="access-lock"><LockKeyhole size={26} /></span>
        <h1>Workspace not available</h1>
        <p>
          This workspace is not included in the current prototype access
          profile. In the live system, access will be determined by the
          permissions returned by the server.
        </p>
        <Link to="/" className="primary-button">Return to workspaces</Link>
      </div>
    </main>
  );
}

function WorkspaceShell({
  workspace,
  activePath
}: {
  workspace: WorkspaceDefinition;
  activePath: string;
}) {
  const activeItem = workspace.navigation.find((item) => item.path === activePath);
  if (!activeItem) {
    return <Navigate to={"/workspace/" + workspace.id} replace />;
  }

  const isOverview = activePath === "";

  return (
    <main className="workspace-layout">
      <aside className="workspace-sidebar" aria-label={workspace.label + " navigation"}>
        <Link to="/" className="sidebar-back">
          <Home size={16} aria-hidden="true" />
          <span>All workspaces</span>
        </Link>

        <div className="sidebar-workspace">
          <span className={"workspace-icon " + workspace.id}>
            <WorkspaceIcon id={workspace.id} size={22} />
          </span>
          <div>
            <small>WORKSPACE</small>
            <strong>{workspace.label}</strong>
          </div>
        </div>

        <div className="sidebar-section-label">WORK AREA</div>
        <nav className="module-navigation">
          {workspace.navigation.map((item) => (
            <NavLink
              key={item.path}
              to={"/workspace/" + workspace.id + (item.path ? "/" + item.path : "")}
              end={item.path === ""}
              className={({ isActive }) =>
                "module-nav-link" + (isActive ? " active" : "")
              }
            >
              {item.path === "" ? (
                <LayoutDashboard size={17} aria-hidden="true" />
              ) : (
                <span className="nav-bullet" />
              )}
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          <ShieldCheck size={16} aria-hidden="true" />
          <span>Module-specific navigation</span>
        </div>
      </aside>

      <section className="workspace-main">
        <div className="workspace-breadcrumb">
          <span>WORKSPACES</span>
          <span>/</span>
          <strong>{workspace.label.toUpperCase()}</strong>
        </div>

        <div className="workspace-page-heading">
          <div>
            <div className="eyebrow">{workspace.shortLabel} WORKSPACE</div>
            <h1>{activeItem.label}</h1>
            <p>{activeItem.description}</p>
          </div>
          <Link to="/" className="secondary-button">
            Switch workspace
          </Link>
        </div>

        {isOverview ? (
          <WorkspaceOverview workspace={workspace} />
        ) : workspace.id === "hr" && activePath === "training" ? (
          <TrainingWorkspace />
        ) : (
          <ModulePagePreview workspace={workspace} pageTitle={activeItem.label} />
        )}

        <div className="ownership-note">
          <span className="ownership-icon"><LockKeyhole size={17} /></span>
          <div>
            <strong>Module ownership boundary</strong>
            <p>{workspace.ownership}</p>
          </div>
        </div>
      </section>
    </main>
  );
}

function WorkspaceOverview({ workspace }: { workspace: WorkspaceDefinition }) {
  return (
    <div className="overview-content">
      <div className="overview-banner">
        <div className={"overview-banner-icon " + workspace.id}>
          <WorkspaceIcon id={workspace.id} size={27} />
        </div>
        <div>
          <span className="eyebrow">DEPARTMENT WORKSPACE</span>
          <h2>{workspace.label}</h2>
          <p>{workspace.description}</p>
        </div>
      </div>

      <div className="section-heading capabilities-heading">
        <div>
          <div className="eyebrow">WORKSPACE SCOPE</div>
          <h2>What belongs here</h2>
        </div>
        <span className="section-note">Prototype structure</span>
      </div>

      <div className="capability-grid">
        {workspace.capabilities.map((capability, index) => (
          <div className="capability-card" key={capability}>
            <span className="capability-number">
              {String(index + 1).padStart(2, "0")}
            </span>
            <span>{capability}</span>
          </div>
        ))}
      </div>

      <div className="empty-data-state">
        <div className="empty-data-icon"><LayoutDashboard size={22} /></div>
        <div>
          <strong>Live dashboard data is not connected</strong>
          <p>
            This branch is proving the navigation and module boundaries first.
            Existing workflows will only be connected after API and permission
            mapping is reviewed.
          </p>
        </div>
      </div>
    </div>
  );
}

function ModulePagePreview({
  workspace,
  pageTitle
}: {
  workspace: WorkspaceDefinition;
  pageTitle: string;
}) {
  return (
    <div className="module-preview">
      <div className="preview-status">
        <span className="preview-status-dot" />
        FRONTEND STRUCTURE PREVIEW
      </div>
      <div className="module-preview-inner">
        <div className={"preview-icon " + workspace.id}>
          <WorkspaceIcon id={workspace.id} size={28} />
        </div>
        <h2>{pageTitle}</h2>
        <p>
          The {pageTitle.toLowerCase()} screen will be implemented inside the
          {workspace.label} module. Its forms, tables, permissions and business
          rules will remain owned by this workspace.
        </p>
        <div className="preview-checklist">
          <div><span>01</span> Confirm existing screens and API contracts</div>
          <div><span>02</span> Define user actions and role permissions</div>
          <div><span>03</span> Build accessible, responsive components</div>
          <div><span>04</span> Connect and regression-test the existing workflow</div>
        </div>
      </div>
    </div>
  );
}