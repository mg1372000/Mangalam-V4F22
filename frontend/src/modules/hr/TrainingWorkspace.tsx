import { useCallback, useEffect, useMemo, useState } from "react";
import type { ChangeEvent, FormEvent, ReactNode } from "react";
import {
  Activity, AlertCircle, ArrowDownToLine, BookOpen, CalendarClock, Check,
  CheckCircle2, ClipboardCheck, FileText, GraduationCap, Layers3, LoaderCircle,
  LockKeyhole, LogIn, Plus, RefreshCw, Search, ShieldCheck, Users, Video, X
} from "lucide-react";
import "./training.css";

type User = { id: string; role: string; name?: string; department?: string; mustChange?: boolean };
type Company = { id: number; code: string; name: string; active: boolean };
type Course = {
  id: number; code: string; title: string; category: string; description?: string; createdBy: string;
  version: number; deliveryMode: string; accessMode: string; mandatory: boolean;
  requiresAssessment: boolean; passMark: number; requiresCompetency: boolean; status: string;
};
type Material = { id: number; title: string; type: string; source: string; url?: string | null; filename?: string | null; mimeType?: string | null; size?: number | null };
type DayPlan = { day: number; title: string; description?: string; topics?: string[]; materialIds?: number[] };
type Assignment = {
  id: number; courseId: number; courseCode: string; courseTitle: string; category: string;
  courseVersion: number; employeeUserId: string; employeeNo: string; employeeName: string;
  department: string; targetScope: string; contextType: string; contextRef: string;
  dueDate?: string | null; mandatory: boolean; status: string; displayStatus: string;
  completedAt?: string | null; requiresAssessment: boolean; requiresCompetency: boolean;
  inductionProgram?: { id: number; title: string; durationDays: number; daySchedule: DayPlan[]; assessmentSettings: { requiresAssessment: boolean; passMark: number } } | null;
};
type Employee = { userId: string; employeeNo: string; name: string; department: string; status: string };
type Competency = {
  id: number; assignmentId: number; employeeUserId: string; employeeNo: string;
  employeeName: string; department: string; courseTitle: string; status: string;
  evidence: Record<string, unknown>; departmentReviewer?: string | null; departmentDecision?: string | null;
  qaReviewer?: string | null; qaDecision?: string | null;
};
type Program = { id: number; courseId: number; courseCode: string; courseTitle: string; title: string; durationDays: number; daySchedule: DayPlan[]; active: boolean };
type Report = { courseId: number; code: string; title: string; category: string; assigned: number; completed: number; failed: number; overdue: number };
type Question = { id: number; question: string; options: string[]; points: number; required: boolean };
type Notice = { tone: "success" | "error" | "info"; text: string };
type ApiProblem = Error & { status?: number; data?: Record<string, unknown> };
type LoginPayload = { token: string; user: User };
type Assessment = { assignment: Assignment; attemptId: number; attemptNo: number; questions: Question[] };
const TOKEN_KEY = "mpm_tok";
const CATEGORIES = ["Induction", "Departmental", "Safety", "CAPA", "SOP", "Technical", "General", "Compliance"];

async function api<T>(token: string, path: string, method = "GET", body?: unknown): Promise<T> {
  const headers: Record<string, string> = { "X-Session": token };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const response = await fetch(path, {
    method, headers, credentials: "same-origin",
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  let data: Record<string, unknown> = {};
  try { data = await response.json() as Record<string, unknown>; } catch { data = {}; }
  if (!response.ok) {
    const error = new Error(typeof data.error === "string" ? data.error : "Request failed (" + response.status + ")") as ApiProblem;
    error.status = response.status;
    error.data = data;
    throw error;
  }
  return data as T;
}

function niceDate(value?: string | null): string {
  if (!value) return "Not set";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}

function dateToday(): string {
  const date = new Date();
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

function toBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const value = String(reader.result || "");
      resolve(value.slice(value.indexOf(",") + 1));
    };
    reader.onerror = () => reject(new Error("Could not read the selected file."));
    reader.readAsDataURL(file);
  });
}

function Message({ notice }: { notice: Notice }) {
  const Icon = notice.tone === "success" ? CheckCircle2 : notice.tone === "error" ? AlertCircle : ShieldCheck;
  return <div className={"tw-notice " + notice.tone}><Icon size={16} />{notice.text}</div>;
}

function Badge({ children, tone = "neutral" }: { children: ReactNode; tone?: string }) {
  return <span className={"tw-badge " + tone}>{children}</span>;
}

function Blank({ icon, title, description }: { icon: ReactNode; title: string; description: string }) {
  return <div className="tw-empty"><span>{icon}</span><strong>{title}</strong><p>{description}</p></div>;
}

export function TrainingWorkspace() {
  const [token, setToken] = useState(() => window.sessionStorage.getItem(TOKEN_KEY) || "");
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [companyId, setCompanyId] = useState("");
  const [companies, setCompanies] = useState<Company[]>([]);
  const [courses, setCourses] = useState<Course[]>([]);
  const [mine, setMine] = useState<Assignment[]>([]);
  const [register, setRegister] = useState<Assignment[]>([]);
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [competencies, setCompetencies] = useState<Competency[]>([]);
  const [programs, setPrograms] = useState<Program[]>([]);
  const [reports, setReports] = useState<Report[]>([]);
  const [reminders, setReminders] = useState<Assignment[]>([]);
  const [overview, setOverview] = useState<{ courses?: number; assignments?: Record<string, number> }>({});
  const [tab, setTab] = useState("learning");
  const [search, setSearch] = useState("");
  const [login, setLogin] = useState({ id: "", password: "" });
  const [pw, setPw] = useState({ old: "", next: "", confirm: "" });
  const [courseForm, setCourseForm] = useState({
    code: "", title: "", category: "General", description: "", deliveryMode: "BOTH",
    accessMode: "BOTH", mandatory: false, requiresAssessment: true, passMark: "70",
    maxAttempts: "3", validityDays: "", requiresCompetency: false
  });
  const [editorId, setEditorId] = useState<number | null>(null);
  const [editorMaterials, setEditorMaterials] = useState<Material[]>([]);
  const [materialForm, setMaterialForm] = useState({
    title: "", resourceType: "TEXT", sourceType: "LOCAL", body: "", externalUrl: ""
  });
  const [materialFile, setMaterialFile] = useState<File | null>(null);
  const [questionForm, setQuestionForm] = useState({ question: "", options: "", correct: "1" });
  const [assignmentForm, setAssignmentForm] = useState({
    courseId: "", scope: "INDIVIDUAL", employeeIds: [] as string[], manualIds: "",
    department: "", shiftId: "", dueDate: "", mandatory: true, contextType: "GENERAL", contextRef: ""
  });
  const [programForm, setProgramForm] = useState({ title: "Common New-Joinee Induction", courseId: "", duration: "3" });
  const [dayPlan, setDayPlan] = useState<DayPlan[]>([
    { day: 1, title: "Company and safety induction", description: "", topics: [], materialIds: [] },
    { day: 2, title: "Policies and quality basics", description: "", topics: [], materialIds: [] },
    { day: 3, title: "Assessment and review", description: "", topics: [], materialIds: [] }
  ]);
  const [reviewText, setReviewText] = useState<Record<number, string>>({});
  const [inductionRange, setInductionRange] = useState({ from: dateToday(), to: dateToday() });
  const [selectedAssignment, setSelectedAssignment] = useState<Assignment | null>(null);
  const [materials, setMaterials] = useState<Material[]>([]);
  const [assessment, setAssessment] = useState<Assessment | null>(null);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [evidence, setEvidence] = useState("");

  const isHr = user ? ["admin", "hr"].includes(user.role) : false;
  const canApprove = user ? ["admin", "hr", "manager", "qa"].includes(user.role) : false;
  const canInduct = isHr;
  const canReport = user ? ["admin", "hr", "manager"].includes(user.role) : false;
  const canRegister = user ? ["admin", "hr", "manager", "supervisor", "qa"].includes(user.role) : false;

  const toast = useCallback((text: string, tone: Notice["tone"] = "success") => setNotice({ text, tone }), []);
  const get = useCallback(<T,>(path: string) => api<T>(token, path), [token]);
  const post = useCallback(<T,>(path: string, body: unknown) => api<T>(token, path, "POST", body), [token]);

  const logoutLocal = useCallback((message?: string) => {
    window.sessionStorage.removeItem(TOKEN_KEY);
    setToken("");
    setUser(null);
    setReady(true);
    if (message) setNotice({ text: message, tone: "info" });
  }, []);

  useEffect(() => {
    if (!token) {
      setUser(null);
      setReady(true);
      return;
    }
    let current = true;
    setReady(false);
    api<{ user: User | null }>(token, "/api/me")
      .then((result) => {
        if (!current) return;
        if (!result.user) logoutLocal();
        else setUser(result.user);
      })
      .catch(() => { if (current) logoutLocal("Session expired. Please sign in again."); })
      .finally(() => { if (current) setReady(true); });
    return () => { current = false; };
  }, [token, logoutLocal]);

  const reload = useCallback(async () => {
    if (!user || !token) return;
    if (isHr && !companyId) {
      setLoading(true);
      try {
        const result = await get<{ companies: Company[] }>("/api/hr/companies");
        setCompanies(result.companies || []);
        const first = result.companies?.find((company) => company.active);
        if (first) setCompanyId(String(first.id));
        else toast("No active company is configured yet.", "info");
      } catch (error) {
        toast(error instanceof Error ? error.message : "Could not load HR companies.", "error");
      } finally {
        setLoading(false);
      }
      return;
    }
    setLoading(true);
    const companyQuery = isHr ? "?companyId=" + encodeURIComponent(companyId) : "";
    const tasks: Promise<unknown>[] = [
      get<{ courses: Course[] }>("/api/hr/training/courses" + companyQuery),
      get<{ assignments: Assignment[] }>("/api/hr/training/my"),
      get<{ reminders: Assignment[] }>("/api/hr/training/reminders" + (isHr ? companyQuery + "&days=14" : "?days=14"))
    ];
    if (isHr) {
      tasks.push(get<{ companies: Company[] }>("/api/hr/companies"));
      tasks.push(get<{ employees: Employee[] }>("/api/hr/employees"));
    }
    tasks.push(get<{ courses?: number; assignments?: Record<string, number> }>("/api/hr/training/overview" + (isHr ? companyQuery : "")));
    if (canRegister) tasks.push(get<{ assignments: Assignment[] }>("/api/hr/training/assignments" + companyQuery));
    if (canApprove) tasks.push(get<{ competencies: Competency[] }>("/api/hr/training/competencies" + companyQuery));
    if (canInduct) tasks.push(get<{ programs: Program[] }>("/api/hr/training/induction-programs" + companyQuery));
    if (canReport) tasks.push(get<{ reports: Report[] }>("/api/hr/training/reports" + companyQuery));
    const settled = await Promise.allSettled(tasks);
    const values = settled.map((entry) => entry.status === "fulfilled" ? entry.value : undefined);
    let index = 0;
    setCourses((values[index++] as { courses?: Course[] } | undefined)?.courses || []);
    setMine((values[index++] as { assignments?: Assignment[] } | undefined)?.assignments || []);
    setReminders((values[index++] as { reminders?: Assignment[] } | undefined)?.reminders || []);
    if (isHr) {
      setCompanies((values[index++] as { companies?: Company[] } | undefined)?.companies || []);
      setEmployees((values[index++] as { employees?: Employee[] } | undefined)?.employees || []);
    }
    setOverview(values[index++] as { courses?: number; assignments?: Record<string, number> } || {});
    setRegister(canRegister ? ((values[index++] as { assignments?: Assignment[] } | undefined)?.assignments || []) : []);
    setCompetencies(canApprove ? ((values[index++] as { competencies?: Competency[] } | undefined)?.competencies || []) : []);
    setPrograms(canInduct ? ((values[index++] as { programs?: Program[] } | undefined)?.programs || []) : []);
    setReports(canReport ? ((values[index++] as { reports?: Report[] } | undefined)?.reports || []) : []);
    setLoading(false);
  }, [user, token, isHr, companyId, canRegister, canApprove, canInduct, canReport, get, toast]);

  useEffect(() => {
    if (ready && user && token) void reload();
  }, [ready, user, token, companyId, reload]);

  useEffect(() => {
    if (editorId === null) { setEditorMaterials([]); return; }
    const query = isHr ? "?companyId=" + encodeURIComponent(companyId) : "";
    get<{ materials: Material[] }>("/api/hr/training/courses/" + editorId + "/materials" + query)
      .then((result) => setEditorMaterials(result.materials || []))
      .catch((error) => toast(error instanceof Error ? error.message : "Could not load course content.", "error"));
  }, [editorId, isHr, companyId, get, toast]);

  const tabs = useMemo(() => {
    const items = [
      { id: "learning", label: "My learning", icon: <BookOpen size={16} /> },
      { id: "courses", label: "Course library", icon: <Layers3 size={16} /> }
    ];
    if (canRegister) items.push({ id: "assignments", label: "Assignments", icon: <Users size={16} /> });
    if (canInduct) items.push({ id: "induction", label: "Common induction", icon: <CalendarClock size={16} /> });
    if (canApprove) items.push({ id: "approvals", label: "Competency approvals", icon: <ClipboardCheck size={16} /> });
    if (canReport) items.push({ id: "reports", label: "Reports", icon: <Activity size={16} /> });
    return items;
  }, [canRegister, canInduct, canApprove, canReport]);

  useEffect(() => {
    if (!tabs.some((item) => item.id === tab)) setTab("learning");
  }, [tabs, tab]);

  const filteredCourses = useMemo(() => {
    const query = search.trim().toLowerCase();
    return courses.filter((course) => !query || [course.code, course.title, course.category, course.description].some((value) => String(value || "").toLowerCase().includes(query)));
  }, [courses, search]);

  const filteredRegister = useMemo(() => {
    const query = search.trim().toLowerCase();
    return register.filter((row) => !query || [row.courseTitle, row.courseCode, row.employeeName, row.employeeNo, row.department].some((value) => String(value || "").toLowerCase().includes(query)));
  }, [register, search]);

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    try {
      const result = await api<LoginPayload>("", "/api/login", "POST", { id: login.id.trim(), password: login.password });
      window.sessionStorage.setItem(TOKEN_KEY, result.token);
      setToken(result.token);
      setUser(result.user);
      if (result.user.mustChange) setPw({ old: login.password, next: "", confirm: "" });
      setLogin({ id: login.id.trim(), password: "" });
      if (!result.user.mustChange) toast("Signed in to the existing Mangalam account.");
    } catch (error) {
      toast(error instanceof Error ? error.message : "Sign in failed.", "error");
    } finally { setBusy(false); }
  }

  async function changePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pw.next !== pw.confirm) { toast("The new passwords do not match.", "error"); return; }
    setBusy(true);
    try {
      await post("/api/change-password", { old: pw.old, new: pw.next });
      // Normal password change revokes all sessions, including the current one.
      const result = await api<LoginPayload>("", "/api/login", "POST", { id: user?.id || login.id, password: pw.next });
      window.sessionStorage.setItem(TOKEN_KEY, result.token);
      setPw({ old: "", next: "", confirm: "" });
      setToken(result.token);
      setUser(result.user);
      toast("Password updated. A fresh session is active.");
    } catch (error) {
      toast(error instanceof Error ? error.message : "Password change failed.", "error");
    } finally { setBusy(false); }
  }

  async function signOut() {
    try { await post("/api/logout", {}); } catch { /* clear local credentials even offline */ }
    logoutLocal("You have signed out.");
  }

  async function createCourse(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    try {
      const body = {
        ...courseForm,
        companyId: isHr ? Number(companyId) : undefined,
        passMark: Number(courseForm.passMark),
        maxAttempts: Number(courseForm.maxAttempts),
        validityDays: courseForm.validityDays ? Number(courseForm.validityDays) : null
      };
      const result = await post<{ courseId: number }>("/api/hr/training/courses", body);
      setEditorId(result.courseId);
      setTab("courses");
      await reload();
      toast("Draft course created. Add materials and assessment questions before publishing.");
    } catch (error) {
      toast(error instanceof Error ? error.message : "Could not create course.", "error");
    } finally { setBusy(false); }
  }

  async function addMaterial(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (editorId === null) return;
    setBusy(true);
    try {
      const body: Record<string, unknown> = { title: materialForm.title, resourceType: materialForm.resourceType, sourceType: materialForm.sourceType };
      if (materialForm.resourceType === "TEXT") body.body = materialForm.body;
      else if (materialForm.resourceType === "LINK" || materialForm.sourceType === "EXTERNAL") body.externalUrl = materialForm.externalUrl;
      else {
        if (!materialFile) throw new Error("Choose a file first.");
        body.filename = materialFile.name;
        body.contentBase64 = await toBase64(materialFile);
      }
      await post("/api/hr/training/courses/" + editorId + "/materials", body);
      setMaterialForm({ title: "", resourceType: "TEXT", sourceType: "LOCAL", body: "", externalUrl: "" });
      setMaterialFile(null);
      const query = isHr ? "?companyId=" + encodeURIComponent(companyId) : "";
      const result = await get<{ materials: Material[] }>("/api/hr/training/courses/" + editorId + "/materials" + query);
      setEditorMaterials(result.materials || []);
      toast("Material added to the draft version.");
    } catch (error) {
      toast(error instanceof Error ? error.message : "Could not add material.", "error");
    } finally { setBusy(false); }
  }

  async function addQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (editorId === null) return;
    const options = questionForm.options.split("\n").map((value) => value.trim()).filter(Boolean);
    setBusy(true);
    try {
      await post("/api/hr/training/courses/" + editorId + "/questions", {
        question: questionForm.question, options, correctOptionIndex: Number(questionForm.correct), points: 1, required: true
      });
      setQuestionForm({ question: "", options: "", correct: "0" });
      toast("Question added. Correct answers remain on the server.");
    } catch (error) {
      toast(error instanceof Error ? error.message : "Could not add question.", "error");
    } finally { setBusy(false); }
  }

  async function publishCourse(course: Course) {
    if (!window.confirm("Publish " + course.code + " version " + course.version + "?")) return;
    setBusy(true);
    try {
      await post("/api/hr/training/courses/" + course.id + "/publish", {});
      setEditorId(null);
      await reload();
      toast("Course version published.");
    } catch (error) {
      toast(error instanceof Error ? error.message : "Could not publish this course.", "error");
    } finally { setBusy(false); }
  }

  async function newVersion(course: Course) {
    if (!window.confirm("Create a new draft version of " + course.code + "?")) return;
    setBusy(true);
    try {
      await post("/api/hr/training/courses/" + course.id + "/new-version", {});
      setEditorId(course.id);
      await reload();
      toast("New version created. Add the new version content before publishing.");
    } catch (error) {
      toast(error instanceof Error ? error.message : "Could not create a new version.", "error");
    } finally { setBusy(false); }
  }

  async function assignTraining(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    try {
      const scope = assignmentForm.scope;
      let target: Record<string, unknown>;
      if (scope === "INDIVIDUAL" || scope === "CAPA") {
        const ids = employees.length ? assignmentForm.employeeIds : assignmentForm.manualIds.split(",").map((id) => id.trim()).filter(Boolean);
        target = { scope, employeeIds: ids };
      } else if (scope === "DEPARTMENT") target = { scope, department: assignmentForm.department };
      else if (scope === "SHIFT") target = { scope, shiftId: Number(assignmentForm.shiftId) };
      else target = { scope };
      await post("/api/hr/training/assignments", {
        courseId: Number(assignmentForm.courseId), target,
        dueDate: assignmentForm.dueDate || null, mandatory: assignmentForm.mandatory,
        contextType: scope === "CAPA" ? "CAPA" : assignmentForm.contextType,
        contextRef: assignmentForm.contextRef
      });
      await reload();
      setAssignmentForm((value) => ({ ...value, employeeIds: [], manualIds: "", contextRef: "" }));
      toast("Training assignments created. Existing active assignments were skipped.");
    } catch (error) {
      toast(error instanceof Error ? error.message : "Could not create assignments.", "error");
    } finally { setBusy(false); }
  }

  async function openAssignment(assignment: Assignment) {
    setBusy(true);
    try {
      const result = await get<{ materials: Material[] }>("/api/hr/training/courses/" + assignment.courseId + "/materials?assignmentId=" + assignment.id);
      setSelectedAssignment(assignment);
      setMaterials(result.materials || []);
    } catch (error) {
      toast(error instanceof Error ? error.message : "Could not load course content.", "error");
    } finally { setBusy(false); }
  }

  async function selfEnrol(course: Course) {
    setBusy(true);
    try {
      await post("/api/hr/training/courses/" + course.id + "/enrol", {});
      await reload();
      setTab("learning");
      toast("You are enrolled. The course is now in My learning.");
    } catch (error) {
      toast(error instanceof Error ? error.message : "Could not enrol in this course.", "error");
    } finally { setBusy(false); }
  }

  async function startAssignment(assignment: Assignment) {
    setBusy(true);
    try {
      await post("/api/hr/training/assignments/" + assignment.id + "/start", {});
      await reload();
      toast("Learning started.");
    } catch (error) { toast(error instanceof Error ? error.message : "Could not start training.", "error"); }
    finally { setBusy(false); }
  }

  async function completeAssignment(assignment: Assignment) {
    setBusy(true);
    try {
      await post("/api/hr/training/assignments/" + assignment.id + "/complete", {});
      await reload();
      toast("Training marked complete.");
    } catch (error) { toast(error instanceof Error ? error.message : "Could not complete training.", "error"); }
    finally { setBusy(false); }
  }

  async function startAssessment(assignment: Assignment) {
    setBusy(true);
    try {
      const result = await post<{ attemptId: number; attemptNo: number; questions: Question[] }>("/api/hr/training/assignments/" + assignment.id + "/assessment/start", {});
      setAssessment({ assignment, ...result });
      setAnswers({});
    } catch (error) { toast(error instanceof Error ? error.message : "Could not start assessment.", "error"); }
    finally { setBusy(false); }
  }

  async function submitAssessment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!assessment) return;
    setBusy(true);
    try {
      const result = await post<{ score: number; passed: boolean; attemptsUsed: number; maxAttempts: number }>("/api/hr/training/attempts/" + assessment.attemptId + "/submit", { answers });
      setAssessment(null);
      await reload();
      toast(result.passed
        ? "Assessment passed with " + result.score + "%."
        : "Score " + result.score + "%. " + result.attemptsUsed + " of " + result.maxAttempts + " attempts used.",
      result.passed ? "success" : "info");
    } catch (error) { toast(error instanceof Error ? error.message : "Could not submit assessment.", "error"); }
    finally { setBusy(false); }
  }

  async function requestCompetency(assignment: Assignment) {
    if (!evidence.trim()) { toast("Enter a practical observation first.", "error"); return; }
    setBusy(true);
    try {
      await post("/api/hr/training/assignments/" + assignment.id + "/competency", { evidence: { observation: evidence.trim() } });
      setEvidence("");
      await reload();
      toast("Practical competency request sent for Department review.");
    } catch (error) { toast(error instanceof Error ? error.message : "Could not request competency review.", "error"); }
    finally { setBusy(false); }
  }

  async function reviewCompetency(item: Competency, stage: "department" | "qa", decision: "APPROVE" | "REJECT") {
    setBusy(true);
    try {
      await post("/api/hr/training/competencies/" + item.id + "/" + stage + "-review", { decision, remarks: reviewText[item.id] || "" });
      await reload();
      toast(stage.toUpperCase() + " " + decision.toLowerCase() + " saved.");
    } catch (error) { toast(error instanceof Error ? error.message : "Could not save review.", "error"); }
    finally { setBusy(false); }
  }

  async function createInduction(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const course = courses.find((item) => String(item.id) === programForm.courseId);
    if (!course) { toast("Select a published Induction course.", "error"); return; }
    const duration = Number(programForm.duration);
    if (!Number.isInteger(duration) || duration < 1 || duration > 90 || dayPlan.length > duration) {
      toast("Keep the day-wise schedule within the configured 1–90 day programme duration.", "error");
      return;
    }
    setBusy(true);
    try {
      await post("/api/hr/training/induction-programs", {
        companyId: Number(companyId), courseId: course.id, title: programForm.title,
        durationDays: duration,
        daySchedule: dayPlan.map((day, index) => ({
          day: index + 1, title: day.title, description: day.description || "",
          topics: day.topics || [], materialIds: day.materialIds || []
        })),
        assessmentSettings: { requiresAssessment: course.requiresAssessment, passMark: course.passMark },
        active: false
      });
      await reload();
      toast("Common induction programme saved. Activate it after reviewing the schedule.");
    } catch (error) { toast(error instanceof Error ? error.message : "Could not save induction programme.", "error"); }
    finally { setBusy(false); }
  }

  async function activateProgram(program: Program) {
    if (!window.confirm("Activate " + program.title + "? The current active programme for this company will be deactivated.")) return;
    setBusy(true);
    try {
      await post("/api/hr/training/induction-programs/" + program.id + "/activate", {});
      await reload();
      toast("Induction programme activated.");
    } catch (error) { toast(error instanceof Error ? error.message : "Could not activate programme.", "error"); }
    finally { setBusy(false); }
  }

  async function enrolJoiners(program: Program) {
    if (!window.confirm("Create common induction assignments for active employees who joined between " + niceDate(inductionRange.from) + " and " + niceDate(inductionRange.to) + "?")) return;
    setBusy(true);
    try {
      const result = await post<{ count: number }>("/api/hr/training/induction-programs/" + program.id + "/enrol-new-joiners", {
        joiningDateFrom: inductionRange.from, joiningDateTo: inductionRange.to
      });
      await reload();
      toast(result.count + " new-joiner assignment(s) created.");
    } catch (error) { toast(error instanceof Error ? error.message : "Could not enrol joiners.", "error"); }
    finally { setBusy(false); }
  }

  async function openMaterial(item: Material) {
    if (!item.url) return;
    if (item.source === "EXTERNAL" || item.type === "LINK") {
      window.open(item.url, "_blank", "noopener,noreferrer");
      return;
    }
    try {
      const response = await fetch(item.url, { headers: { "X-Session": token }, credentials: "same-origin" });
      if (!response.ok) throw new Error("Training file access was denied.");
      const objectUrl = URL.createObjectURL(await response.blob());
      const anchor = document.createElement("a");
      anchor.href = objectUrl;
      anchor.target = "_blank";
      anchor.rel = "noopener";
      anchor.download = item.filename || item.title;
      anchor.click();
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 60000);
    } catch (error) { toast(error instanceof Error ? error.message : "Could not download material.", "error"); }
  }

  function updateDay(index: number, patch: Partial<DayPlan>) {
    setDayPlan((current) => current.map((day, i) => i === index ? { ...day, ...patch } : day));
  }

  async function pickProgramCourse(courseId: string) {
    setProgramForm((current) => ({ ...current, courseId }));
    if (!courseId) return;
    try {
      const result = await get<{ materials: Material[] }>("/api/hr/training/courses/" + courseId + "/materials");
      setMaterials(result.materials || []);
    } catch (error) { toast(error instanceof Error ? error.message : "Could not read course materials.", "error"); }
  }

  if (!ready) return <div className="tw-loading"><LoaderCircle size={22} className="tw-spin" /> Checking your Mangalam session…</div>;

  if (!user) {
    return (
      <div className="tw-auth-shell">
        <div className="tw-auth-card">
          <span className="tw-auth-icon"><GraduationCap size={26} /></span>
          <div className="tw-kicker">MANGALAM · HUMAN RESOURCES</div>
          <h2>Sign in to Training</h2>
          <p>Use your existing Mangalam account. Training actions are re-checked by the Flask API against your role and company.</p>
          <form className="tw-form" onSubmit={signIn}>
            <label>User ID<input autoComplete="username" required value={login.id} onChange={(event) => setLogin({ ...login, id: event.target.value })} /></label>
            <label>Password<input type="password" autoComplete="current-password" required value={login.password} onChange={(event) => setLogin({ ...login, password: event.target.value })} /></label>
            <button className="tw-button primary wide" disabled={busy}>{busy ? <LoaderCircle size={16} className="tw-spin" /> : <LogIn size={16} />} Sign in securely</button>
          </form>
          <div className="tw-auth-note"><LockKeyhole size={14} /> Existing per-tab Mangalam session. No separate Training password.</div>
          {notice && <Message notice={notice} />}
        </div>
      </div>
    );
  }

  if (user.mustChange) {
    return (
      <div className="tw-auth-shell">
        <div className="tw-auth-card">
          <span className="tw-auth-icon"><LockKeyhole size={26} /></span>
          <div className="tw-kicker">ACCOUNT SECURITY</div>
          <h2>Change your temporary password</h2>
          <p>Your password change revokes all current sessions. Training will sign in again with the new password.</p>
          <form className="tw-form" onSubmit={changePassword}>
            <label>Current password<input type="password" required value={pw.old} onChange={(event) => setPw({ ...pw, old: event.target.value })} /></label>
            <label>New password<input type="password" autoComplete="new-password" minLength={8} required value={pw.next} onChange={(event) => setPw({ ...pw, next: event.target.value })} /></label>
            <label>Confirm new password<input type="password" autoComplete="new-password" minLength={8} required value={pw.confirm} onChange={(event) => setPw({ ...pw, confirm: event.target.value })} /></label>
            <button className="tw-button primary wide" disabled={busy}>{busy ? <LoaderCircle size={16} className="tw-spin" /> : <ShieldCheck size={16} />} Change password and continue</button>
          </form>
          {notice && <Message notice={notice} />}
        </div>
      </div>
    );
  }

  const openMine = mine.filter((item) => ["ASSIGNED", "IN_PROGRESS"].includes(item.status));
  const published = courses.filter((course) => course.status === "PUBLISHED");
  const assignable = published.filter((course) => ["ASSIGNED", "BOTH"].includes(course.accessMode));
  const inductionCourses = published.filter((course) => course.category === "Induction");
  const activeCompany = companies.find((company) => String(company.id) === companyId);
  const visibleCourses = filteredCourses;
  const visibleRegister = filteredRegister;

  return (
    <div className="training-workspace">
      <div className="tw-userbar">
        <div className="tw-user">
          <span className="tw-avatar">{(user.name || user.id).slice(0, 1).toUpperCase()}</span>
          <span><strong>{user.name || user.id}</strong><small>{user.role.replaceAll("_", " ")}{user.department ? " · " + user.department : ""}</small></span>
        </div>
        <div className="tw-user-actions">
          {isHr && <label className="tw-company">Company<select value={companyId} onChange={(event) => setCompanyId(event.target.value)}>{companies.filter((company) => company.active).map((company) => <option key={company.id} value={company.id}>{company.code} · {company.name}</option>)}</select></label>}
          <button className="tw-button subtle" onClick={() => void reload()} disabled={loading}><RefreshCw size={15} className={loading ? "tw-spin" : ""} /> Refresh</button>
          <button className="tw-button subtle" onClick={() => void signOut()}><LogIn size={15} /> Sign out</button>
        </div>
      </div>

      <div className="tw-page-heading">
        <div><div className="tw-kicker">PEOPLE DEVELOPMENT · LEARNING & COMPETENCY</div><h2>Training workspace</h2><p>Common induction, assigned learning, self-assessment and practical competency verification.</p></div>
        <Badge tone="success"><ShieldCheck size={13} /> API-authorized session</Badge>
      </div>

      {notice && <Message notice={notice} />}
      {isHr && !companyId && companies.length === 0 && !loading ? (
        <Blank icon={<AlertCircle size={25} />} title="No company is configured" description="Create or activate a company in HR before managing company training." />
      ) : (
        <>
          <div className="tw-stats">
            <Stat icon={<BookOpen size={18} />} label="Published courses" value={overview.courses ?? published.length} helper="Available versions" />
            <Stat icon={<Layers3 size={18} />} label="Open assignments" value={openMine.length} helper="Assigned or in progress" />
            <Stat icon={<CalendarClock size={18} />} label="Due / expiring" value={reminders.length} helper="Next 14 days" />
            <Stat icon={<ClipboardCheck size={18} />} label="Approval queue" value={competencies.filter((item) => item.status === "PENDING_DEPARTMENT" || item.status === "PENDING_QA").length} helper="Competency requests" />
          </div>
          <nav className="tw-tabs" aria-label="Training areas">
            {tabs.map((item) => <button key={item.id} className={tab === item.id ? "active" : ""} onClick={() => { setTab(item.id); setSearch(""); }}>{item.icon}{item.label}</button>)}
          </nav>

          {tab === "learning" && (
            <section className="tw-panel">
              <div className="tw-section-head"><div><div className="tw-kicker">EMPLOYEE VIEW</div><h3>My learning plan</h3><p>Assigned courses, learning content, induction schedule and progress.</p></div><span className="tw-count">{mine.length} records</span></div>
              {selectedAssignment && (
                <div className="tw-detail">
                  <div className="tw-detail-head"><div><Badge tone="info">COURSE CONTENT</Badge><h4>{selectedAssignment.courseTitle}</h4><p>{selectedAssignment.courseCode} · Version {selectedAssignment.courseVersion}</p></div><button className="tw-icon-button" aria-label="Close content" onClick={() => { setSelectedAssignment(null); setMaterials([]); }}><X size={18} /></button></div>
                  {selectedAssignment.inductionProgram && <div className="tw-day-plan"><strong><CalendarClock size={16} /> {selectedAssignment.inductionProgram.title} · {selectedAssignment.inductionProgram.durationDays} days</strong>{selectedAssignment.inductionProgram.daySchedule.map((day) => <div className="tw-day-row" key={day.day}><span>DAY {day.day}</span><div><b>{day.title}</b>{day.description && <p>{day.description}</p>}{day.topics?.length ? <small>{day.topics.join(" · ")}</small> : null}</div></div>)}</div>}
                  <div className="tw-material-list">
                    {materials.length === 0 ? <Blank icon={<FileText size={20} />} title="No active content" description="Contact the course owner if training material is missing." /> : materials.map((item) => <button key={item.id} className="tw-material" onClick={() => void openMaterial(item)}><span>{item.type === "VIDEO" ? <Video size={18} /> : <FileText size={18} />}</span><span><b>{item.title}</b><small>{item.type} · {item.source}{item.filename ? " · " + item.filename : ""}</small></span><ArrowDownToLine size={16} /></button>)}
                  </div>
                  <div className="tw-detail-actions">
                    {selectedAssignment.status === "IN_PROGRESS" && selectedAssignment.requiresAssessment && <button className="tw-button primary" disabled={busy} onClick={() => void startAssessment(selectedAssignment)}>Start self-assessment</button>}
                    {selectedAssignment.status === "IN_PROGRESS" && !selectedAssignment.requiresAssessment && <button className="tw-button primary" disabled={busy} onClick={() => void completeAssignment(selectedAssignment)}>Mark complete</button>}
                    {selectedAssignment.status === "COMPLETED" && selectedAssignment.requiresCompetency && <div className="tw-evidence"><label>Practical observation / evidence<textarea rows={2} value={evidence} onChange={(event) => setEvidence(event.target.value)} placeholder="Describe the practical demonstration…" /></label><button className="tw-button primary" disabled={busy} onClick={() => void requestCompetency(selectedAssignment)}>Request competency approval</button></div>}
                  </div>
                </div>
              )}
              {openMine.length === 0 ? <Blank icon={<GraduationCap size={25} />} title="No open assignments" description="Assigned courses will appear here. You can also browse published self-service courses in the Course library." /> : (
                <div className="tw-card-grid">
                  {openMine.map((item) => <article className="tw-learning-card" key={item.id}>
                    <div className="tw-card-top"><Badge tone={item.mandatory ? "warning" : "neutral"}>{item.mandatory ? "Mandatory" : "Optional"}</Badge><Badge tone={item.status === "IN_PROGRESS" ? "info" : "neutral"}>{item.displayStatus || item.status}</Badge></div>
                    <small className="tw-code">{item.courseCode} · v{item.courseVersion}</small><h4>{item.courseTitle}</h4><p>{item.category} · {item.contextType === "GENERAL" ? "General training" : item.contextType + (item.contextRef ? " · " + item.contextRef : "")}</p>
                    {item.inductionProgram && <div className="tw-induction-line"><CalendarClock size={14} /> {item.inductionProgram.title}</div>}
                    <div className="tw-meta"><span>Due {niceDate(item.dueDate)}</span><span>{item.requiresAssessment ? "Self-assessment" : "No assessment"}</span></div>
                    <div className="tw-card-actions"><button className="tw-button secondary" onClick={() => void openAssignment(item)} disabled={busy}>Open course</button>{item.status === "ASSIGNED" && <button className="tw-button primary" onClick={() => void startAssignment(item)} disabled={busy}>Start learning</button>}</div>
                  </article>)}
                </div>
              )}
            </section>
          )}

          {tab === "courses" && (
            <section className="tw-panel">
              <div className="tw-section-head"><div><div className="tw-kicker">CONTROLLED LEARNING CONTENT</div><h3>Course library</h3><p>Versioned courses, approved materials and server-marked assessments.</p></div><div className="tw-head-actions"><label className="tw-search"><Search size={15} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search courses" /></label></div></div>
              {editorId !== null && <CourseEditor
                course={courses.find((course) => course.id === editorId)}
                materials={editorMaterials}
                materialForm={materialForm}
                setMaterialForm={setMaterialForm}
                setMaterialFile={setMaterialFile}
                questionForm={questionForm}
                setQuestionForm={setQuestionForm}
                busy={busy}
                onAddMaterial={addMaterial}
                onAddQuestion={addQuestion}
                onPublish={publishCourse}
                onClose={() => setEditorId(null)}
              />}
              {visibleCourses.length === 0 ? <Blank icon={<BookOpen size={25} />} title="No courses found" description="Create a course proposal or ask HR to publish a course for your company." /> : (
                <div className="tw-card-grid">
                  {visibleCourses.map((course) => <article className="tw-course-card" key={course.id}>
                    <div className="tw-card-top"><Badge tone={course.status === "PUBLISHED" ? "success" : "warning"}>{course.status}</Badge><small>{course.category}</small></div>
                    <small className="tw-code">{course.code} · version {course.version}</small><h4>{course.title}</h4><p>{course.description || "No description provided."}</p>
                    <div className="tw-course-tags"><span>{course.deliveryMode.replaceAll("_", " ")}</span><span>{course.accessMode.replaceAll("_", " ")}</span>{course.requiresAssessment && <span>Pass {course.passMark}%</span>}{course.requiresCompetency && <span>Practical approval</span>}</div>
                    <div className="tw-card-actions">
                      {(isHr || course.createdBy === user.id) && <button className="tw-button secondary" onClick={() => setEditorId(course.id)}>View / manage content</button>}
                      {!isHr && course.status === "PUBLISHED" && ["SELF_SERVICE", "BOTH"].includes(course.accessMode) && <button className="tw-button primary" onClick={() => void selfEnrol(course)} disabled={busy}>Self-enrol</button>}
                      {course.status === "PUBLISHED" && (isHr || (course.createdBy === user.id && ["manager", "supervisor", "qa"].includes(user.role))) && <button className="tw-button subtle" onClick={() => void newVersion(course)}>New version</button>}
                    </div>
                  </article>)}
                </div>
              )}
              <div className="tw-create-card">
                <div className="tw-section-head compact"><div><h3>Create a draft course</h3><p>Any employee can prepare a proposal. Publishing is a separate authorized action.</p></div></div>
                <form className="tw-form-grid" onSubmit={createCourse}>
                  <label>Course code<input required maxLength={30} value={courseForm.code} onChange={(event) => setCourseForm({ ...courseForm, code: event.target.value.toUpperCase() })} placeholder="SAF-IND-001" /></label>
                  <label>Course title<input required value={courseForm.title} onChange={(event) => setCourseForm({ ...courseForm, title: event.target.value })} /></label>
                  <label>Category<select value={courseForm.category} onChange={(event) => setCourseForm({ ...courseForm, category: event.target.value })}>{CATEGORIES.map((item) => <option key={item}>{item}</option>)}</select></label>
                  <label>Delivery mode<select value={courseForm.deliveryMode} onChange={(event) => setCourseForm({ ...courseForm, deliveryMode: event.target.value })}><option value="SELF_PACED">Self paced</option><option value="INSTRUCTOR_LED">Instructor led</option><option value="BOTH">Both</option></select></label>
                  <label>Access mode<select value={courseForm.accessMode} onChange={(event) => setCourseForm({ ...courseForm, accessMode: event.target.value })}><option value="ASSIGNED">Assigned</option><option value="SELF_SERVICE">Self service</option><option value="BOTH">Both</option></select></label>
                  <label>Pass mark (%)<input type="number" min="0" max="100" value={courseForm.passMark} onChange={(event) => setCourseForm({ ...courseForm, passMark: event.target.value })} /></label>
                  <label>Maximum attempts<input type="number" min="1" max="10" value={courseForm.maxAttempts} onChange={(event) => setCourseForm({ ...courseForm, maxAttempts: event.target.value })} /></label>
                  <label>Validity days<input type="number" min="1" max="3650" value={courseForm.validityDays} onChange={(event) => setCourseForm({ ...courseForm, validityDays: event.target.value })} placeholder="No expiry" /></label>
                  <label className="tw-span-two">Description<textarea rows={2} value={courseForm.description} onChange={(event) => setCourseForm({ ...courseForm, description: event.target.value })} /></label>
                  <div className="tw-checks">
                    <label><input type="checkbox" checked={courseForm.mandatory} onChange={(event) => setCourseForm({ ...courseForm, mandatory: event.target.checked })} /> Mandatory by default</label>
                    <label><input type="checkbox" checked={courseForm.requiresAssessment} onChange={(event) => setCourseForm({ ...courseForm, requiresAssessment: event.target.checked })} /> Self-assessment required</label>
                    <label><input type="checkbox" checked={courseForm.requiresCompetency} onChange={(event) => setCourseForm({ ...courseForm, requiresCompetency: event.target.checked })} /> Practical competency approval</label>
                  </div>
                  <div className="tw-form-footer"><small>{isHr ? "Company: " + (activeCompany?.name || "Choose a company") : "Saved under your employee company."}</small><button className="tw-button primary" disabled={busy || (isHr && !companyId)}><Plus size={15} /> Create draft</button></div>
                </form>
              </div>
            </section>
          )}

          {tab === "assignments" && (
            <section className="tw-panel">
              <div className="tw-section-head"><div><div className="tw-kicker">TARGETED LEARNING</div><h3>Training assignments</h3><p>Assign mandatory or optional learning to approved people and audiences.</p></div><label className="tw-search"><Search size={15} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search register" /></label></div>
              <div className="tw-two-col">
                <div className="tw-form-card">
                  <h4>Create assignments</h4>
                  <form className="tw-form" onSubmit={assignTraining}>
                    <label>Published course<select required value={assignmentForm.courseId} onChange={(event) => setAssignmentForm({ ...assignmentForm, courseId: event.target.value })}><option value="">Select course</option>{assignable.map((course) => <option key={course.id} value={course.id}>{course.code} · {course.title}</option>)}</select></label>
                    <label>Target audience<select value={assignmentForm.scope} onChange={(event) => setAssignmentForm({ ...assignmentForm, scope: event.target.value, contextType: event.target.value === "CAPA" ? "CAPA" : assignmentForm.contextType })}><option value="INDIVIDUAL">Selected employees</option><option value="DEPARTMENT">Department</option><option value="SHIFT">HR shift</option><option value="CURRENT_DUTY_ROSTER">Current duty roster</option><option value="SAFETY_PERSONNEL">Safety personnel</option><option value="CAPA">CAPA-selected employees</option></select></label>
                    {(assignmentForm.scope === "INDIVIDUAL" || assignmentForm.scope === "CAPA") && (
                      employees.length ? <label>Employees<select multiple size={5} value={assignmentForm.employeeIds} onChange={(event) => setAssignmentForm({ ...assignmentForm, employeeIds: Array.from(event.target.selectedOptions).map((option) => option.value) })}>{employees.filter((employee) => employee.status === "Active").map((employee) => <option key={employee.userId} value={employee.userId}>{employee.employeeNo} · {employee.name} · {employee.department}</option>)}</select><small>Use Ctrl / Command to select multiple employees.</small></label>
                      : <label>Employee login IDs<textarea rows={2} value={assignmentForm.manualIds} onChange={(event) => setAssignmentForm({ ...assignmentForm, manualIds: event.target.value })} placeholder="employee01, employee02" /></label>
                    )}
                    {assignmentForm.scope === "DEPARTMENT" && <label>Department<input required value={assignmentForm.department} onChange={(event) => setAssignmentForm({ ...assignmentForm, department: event.target.value })} /></label>}
                    {assignmentForm.scope === "SHIFT" && <label>HR shift ID<input type="number" min="1" required value={assignmentForm.shiftId} onChange={(event) => setAssignmentForm({ ...assignmentForm, shiftId: event.target.value })} /></label>}
                    <label>Due date<input type="date" value={assignmentForm.dueDate} onChange={(event) => setAssignmentForm({ ...assignmentForm, dueDate: event.target.value })} /></label>
                    <label>Context<select value={assignmentForm.contextType} onChange={(event) => setAssignmentForm({ ...assignmentForm, contextType: event.target.value })}><option value="GENERAL">General</option><option value="CAPA">CAPA</option><option value="SAFETY">Safety</option><option value="INDUCTION">Induction</option></select></label>
                    {(assignmentForm.contextType === "CAPA" || assignmentForm.scope === "CAPA") && <label>CAPA reference<input required value={assignmentForm.contextRef} onChange={(event) => setAssignmentForm({ ...assignmentForm, contextRef: event.target.value })} placeholder="CAPA-2027-001" /></label>}
                    <label className="tw-check-inline"><input type="checkbox" checked={assignmentForm.mandatory} onChange={(event) => setAssignmentForm({ ...assignmentForm, mandatory: event.target.checked })} /> Mandatory assignment</label>
                    <button className="tw-button primary wide" disabled={busy || !assignable.length}><Plus size={15} /> Create assignment</button>
                  </form>
                  <p className="tw-footnote">Supervisor audience is checked against the current duty roster. Manager and QA authority is enforced by the server.</p>
                </div>
                <div className="tw-register">
                  <div className="tw-register-head"><h4>Assignment register</h4><span>{visibleRegister.length} rows</span></div>
                  {!visibleRegister.length ? <Blank icon={<Users size={23} />} title="No assignments found" description="Authorized assignments will appear in this register." /> : <div className="tw-table-wrap"><table className="tw-table"><thead><tr><th>Employee</th><th>Course</th><th>Due</th><th>Status</th></tr></thead><tbody>{visibleRegister.map((item) => <tr key={item.id}><td><b>{item.employeeName}</b><small>{item.employeeNo} · {item.department}</small></td><td><b>{item.courseTitle}</b><small>{item.courseCode}</small></td><td>{niceDate(item.dueDate)}</td><td><Badge tone={item.status === "COMPLETED" ? "success" : item.displayStatus === "OVERDUE" ? "danger" : "info"}>{item.displayStatus || item.status}</Badge></td></tr>)}</tbody></table></div>}
                </div>
              </div>
            </section>
          )}

          {tab === "induction" && (
            <section className="tw-panel">
              <div className="tw-section-head"><div><div className="tw-kicker">NEW-JOINEE PROGRAMME</div><h3>Common induction</h3><p>HR owns the common induction. Department-specific training is assigned separately by the Department Head or Manager.</p></div><Badge tone="info">HR / Admin</Badge></div>
              <div className="tw-two-col induction-columns">
                <div className="tw-form-card">
                  <h4>Configure programme</h4>
                  <form className="tw-form" onSubmit={createInduction}>
                    <label>Programme title<input required value={programForm.title} onChange={(event) => setProgramForm({ ...programForm, title: event.target.value })} /></label>
                    <label>Published Induction course<select required value={programForm.courseId} onChange={(event) => void pickProgramCourse(event.target.value)}><option value="">Select course</option>{inductionCourses.map((course) => <option key={course.id} value={course.id}>{course.code} · {course.title}</option>)}</select></label>
                    <label>Duration in days<input type="number" min="1" max="90" value={programForm.duration} onChange={(event) => setProgramForm({ ...programForm, duration: event.target.value })} /></label>
                    <div className="tw-day-editor-head"><strong>Day-wise schedule</strong><button type="button" className="tw-link-button" onClick={() => setDayPlan((days) => [...days, { day: days.length + 1, title: "", description: "", topics: [], materialIds: [] }])}><Plus size={14} /> Add day</button></div>
                    {dayPlan.map((day, index) => <div className="tw-day-form" key={index}>
                      <div><b>DAY {index + 1}</b>{dayPlan.length > 1 && <button type="button" className="tw-icon-button" onClick={() => setDayPlan((days) => days.filter((_, i) => i !== index).map((item, i) => ({ ...item, day: i + 1 })))} aria-label="Remove day"><X size={14} /></button>}</div>
                      <label>Title<input required value={day.title} onChange={(event) => updateDay(index, { title: event.target.value, day: index + 1 })} /></label>
                      <label>Description<textarea rows={2} value={day.description || ""} onChange={(event) => updateDay(index, { description: event.target.value, day: index + 1 })} /></label>
                      <label>Topics (one per line)<textarea rows={2} value={(day.topics || []).join("\n")} onChange={(event) => updateDay(index, { topics: event.target.value.split("\n").map((value) => value.trim()).filter(Boolean), day: index + 1 })} /></label>
                      {materials.length > 0 && <div className="tw-day-materials"><small>Attach course materials to this day</small>{materials.map((material) => <label key={material.id}><input type="checkbox" checked={(day.materialIds || []).includes(material.id)} onChange={(event) => updateDay(index, { materialIds: event.target.checked ? [...(day.materialIds || []), material.id] : (day.materialIds || []).filter((id) => id !== material.id), day: index + 1 })} /><span>{material.id} · {material.title} ({material.type})</span></label>)}</div>}
                    </div>)}
                    <button className="tw-button primary wide" disabled={busy || !inductionCourses.length}><Plus size={15} /> Save induction programme</button>
                    {programForm.courseId && <p className="tw-footnote">Assessment policy is inherited from the selected published course: {courses.find((item) => String(item.id) === programForm.courseId)?.requiresAssessment ? "assessment required" : "no assessment"}.</p>}
                  </form>
                </div>
                <div className="tw-program-list">
                  <div className="tw-register-head"><h4>Programmes</h4><span>{programs.length}</span></div>
                  {!programs.length ? <Blank icon={<CalendarClock size={22} />} title="No induction programme" description="Publish an Induction-category course before configuring a common programme." /> : programs.map((program) => <article className="tw-program-card" key={program.id}>
                    <div className="tw-card-top"><Badge tone={program.active ? "success" : "neutral"}>{program.active ? "ACTIVE" : "INACTIVE"}</Badge><span>{program.durationDays} days</span></div>
                    <h4>{program.title}</h4><p>{program.courseCode} · {program.courseTitle}</p>
                    <div className="tw-program-days">{program.daySchedule.map((day) => <span key={day.day}>D{day.day} · {day.title}</span>)}</div>
                    {program.active && <div className="tw-date-pair"><label>Joining date from<input type="date" value={inductionRange.from} onChange={(event) => setInductionRange({ ...inductionRange, from: event.target.value })} /></label><label>To<input type="date" value={inductionRange.to} onChange={(event) => setInductionRange({ ...inductionRange, to: event.target.value })} /></label></div>}
                    <div className="tw-card-actions">{!program.active ? <button className="tw-button secondary" onClick={() => void activateProgram(program)} disabled={busy}>Activate</button> : <button className="tw-button primary" onClick={() => void enrolJoiners(program)} disabled={busy}>Enrol new joiners in range</button>}</div>
                  </article>)}
                </div>
              </div>
            </section>
          )}

          {tab === "approvals" && (
            <section className="tw-panel">
              <div className="tw-section-head"><div><div className="tw-kicker">PRACTICAL COMPETENCY</div><h3>Approval queue</h3><p>Department Manager review first, then an independent QA review.</p></div><span className="tw-count">{competencies.length} requests</span></div>
              {!competencies.length ? <Blank icon={<ClipboardCheck size={23} />} title="No approval requests" description="Requests appear after an employee completes a qualifying course and submits practical evidence." /> : <div className="tw-card-grid">
                {competencies.map((item) => <article className="tw-approval-card" key={item.id}>
                  <div className="tw-card-top"><Badge tone={item.status === "APPROVED" ? "success" : item.status === "REJECTED" ? "danger" : "warning"}>{item.status.replaceAll("_", " ")}</Badge><small>Request #{item.id}</small></div>
                  <h4>{item.employeeName}</h4><p>{item.employeeNo} · {item.department}</p><b>{item.courseTitle}</b>
                  <div className="tw-evidence-view"><small>EMPLOYEE EVIDENCE</small><p>{String(item.evidence?.observation || "No evidence text supplied.")}</p></div>
                  {item.status === "PENDING_DEPARTMENT" && user.role === "manager" && <div className="tw-review"><textarea rows={2} value={reviewText[item.id] || ""} onChange={(event) => setReviewText({ ...reviewText, [item.id]: event.target.value })} placeholder="Department remarks (optional)" /><button className="tw-button primary" onClick={() => void reviewCompetency(item, "department", "APPROVE")} disabled={busy}><Check size={15} /> Approve</button><button className="tw-button danger" onClick={() => void reviewCompetency(item, "department", "REJECT")} disabled={busy}>Reject</button></div>}
                  {item.status === "PENDING_QA" && user.role === "qa" && <div className="tw-review"><textarea rows={2} value={reviewText[item.id] || ""} onChange={(event) => setReviewText({ ...reviewText, [item.id]: event.target.value })} placeholder="QA remarks (optional)" /><button className="tw-button primary" onClick={() => void reviewCompetency(item, "qa", "APPROVE")} disabled={busy}><ShieldCheck size={15} /> QA approve</button><button className="tw-button danger" onClick={() => void reviewCompetency(item, "qa", "REJECT")} disabled={busy}>QA reject</button></div>}
                  {item.departmentDecision && <small className="tw-review-note">Department: {item.departmentDecision} · {item.departmentReviewer || "Reviewer"}</small>}
                  {item.qaDecision && <small className="tw-review-note">QA: {item.qaDecision} · {item.qaReviewer || "Reviewer"}</small>}
                </article>)}
              </div>}
              {(user.role === "admin" || user.role === "hr") && <p className="tw-footnote">Admin/HR can view the company queue. Only the authorized Manager and a different QA reviewer can record decisions.</p>}
            </section>
          )}

          {tab === "reports" && (
            <section className="tw-panel">
              <div className="tw-section-head"><div><div className="tw-kicker">COMPLIANCE MONITORING</div><h3>Training reports</h3><p>Course assignment, completion, failure and overdue totals.</p></div><span className="tw-count">{reports.length} courses</span></div>
              {!reports.length ? <Blank icon={<Activity size={23} />} title="No training report data" description="Course-level totals appear after training assignments are created." /> : <div className="tw-table-wrap"><table className="tw-table tw-report-table"><thead><tr><th>Course</th><th>Assigned</th><th>Completed</th><th>Failed</th><th>Overdue</th><th>Completion</th></tr></thead><tbody>{reports.map((row) => { const percent = row.assigned ? Math.round((row.completed / row.assigned) * 100) : 0; return <tr key={row.courseId}><td><b>{row.title}</b><small>{row.code} · {row.category}</small></td><td>{row.assigned}</td><td>{row.completed}</td><td>{row.failed}</td><td>{row.overdue}</td><td><div className="tw-progress"><span style={{ width: percent + "%" }} /><b>{percent}%</b></div></td></tr>; })}</tbody></table></div>}
            </section>
          )}
        </>
      )}

      {assessment && <div className="tw-modal-backdrop"><div className="tw-modal" role="dialog" aria-modal="true" aria-labelledby="tw-assessment-title">
        <div className="tw-modal-head"><div><div className="tw-kicker">SELF-ASSESSMENT · ATTEMPT {assessment.attemptNo}</div><h3 id="tw-assessment-title">{assessment.assignment.courseTitle}</h3><p>Answers are marked by the server. The answer key is not sent to the browser.</p></div><button className="tw-icon-button" aria-label="Close" onClick={() => setAssessment(null)}><X size={18} /></button></div>
        <form className="tw-form" onSubmit={submitAssessment}>
          {assessment.questions.map((question, index) => <fieldset className="tw-question" key={question.id}><legend>{index + 1}. {question.question} {question.required && <em>Required</em>}</legend>{question.options.map((option, optionIndex) => <label key={optionIndex}><input type="radio" name={"q-" + question.id} checked={answers[String(question.id)] === optionIndex} onChange={() => setAnswers({ ...answers, [String(question.id)]: optionIndex })} />{option}</label>)}</fieldset>)}
          <div className="tw-modal-actions"><button type="button" className="tw-button secondary" onClick={() => setAssessment(null)}>Cancel</button><button className="tw-button primary" disabled={busy}><CheckCircle2 size={15} /> Submit answers</button></div>
        </form>
      </div></div>}
    </div>
  );
}

function Stat({ icon, label, value, helper }: { icon: ReactNode; label: string; value: number; helper: string }) {
  return <div className="tw-stat"><span>{icon}</span><div><small>{label}</small><b>{value}</b><em>{helper}</em></div></div>;
}

function CourseEditor({
  course, materials, materialForm, setMaterialForm, setMaterialFile,
  questionForm, setQuestionForm, busy, onAddMaterial, onAddQuestion, onPublish, onClose
}: {
  course?: Course;
  materials: Material[];
  materialForm: { title: string; resourceType: string; sourceType: string; body: string; externalUrl: string };
  setMaterialForm: (value: { title: string; resourceType: string; sourceType: string; body: string; externalUrl: string }) => void;
  setMaterialFile: (file: File | null) => void;
  questionForm: { question: string; options: string; correct: string };
  setQuestionForm: (value: { question: string; options: string; correct: string }) => void;
  busy: boolean;
  onAddMaterial: (event: FormEvent<HTMLFormElement>) => void;
  onAddQuestion: (event: FormEvent<HTMLFormElement>) => void;
  onPublish: (course: Course) => void;
  onClose: () => void;
}) {
  if (!course) return <div className="tw-editor-loading"><LoaderCircle size={17} className="tw-spin" /> Loading course editor…</div>;
  return <div className="tw-editor">
    <div className="tw-editor-head"><div><div className="tw-kicker">COURSE VERSION EDITOR</div><h4>{course.code} · {course.title}</h4><p>Version {course.version} · {course.status}</p></div><div className="tw-editor-tools">{course.status === "DRAFT" && <button className="tw-button primary" disabled={busy} onClick={() => onPublish(course)}>Publish version</button>}<button className="tw-icon-button" onClick={onClose} aria-label="Close course editor"><X size={17} /></button></div></div>
    <div className="tw-editor-grid">
      <div><h5>Learning materials</h5>{materials.length === 0 ? <p className="tw-muted">No content added to this version.</p> : materials.map((item) => <div className="tw-editor-material" key={item.id}><FileText size={15} /><span><b>{item.title}</b><small>#{item.id} · {item.type} · {item.source}</small></span></div>)}
        {course.status === "DRAFT" && <form className="tw-form" onSubmit={onAddMaterial}><label>Material title<input required value={materialForm.title} onChange={(event) => setMaterialForm({ ...materialForm, title: event.target.value })} /></label><label>Type<select value={materialForm.resourceType} onChange={(event) => setMaterialForm({ ...materialForm, resourceType: event.target.value, sourceType: event.target.value === "LINK" ? "EXTERNAL" : "LOCAL" })}><option value="TEXT">Text notes</option><option value="PDF">PDF</option><option value="VIDEO">Video</option><option value="LINK">External link</option></select></label>{(materialForm.resourceType === "PDF" || materialForm.resourceType === "VIDEO") && <label>Source<select value={materialForm.sourceType} onChange={(event) => setMaterialForm({ ...materialForm, sourceType: event.target.value })}><option value="LOCAL">Upload file</option><option value="EXTERNAL">HTTPS link</option></select></label>}{materialForm.resourceType === "TEXT" && <label>Training text<textarea required rows={3} value={materialForm.body} onChange={(event) => setMaterialForm({ ...materialForm, body: event.target.value })} /></label>}{(materialForm.resourceType === "LINK" || materialForm.sourceType === "EXTERNAL") && <label>HTTPS URL<input required type="url" value={materialForm.externalUrl} onChange={(event) => setMaterialForm({ ...materialForm, externalUrl: event.target.value })} placeholder="https://…" /></label>}{(materialForm.resourceType === "PDF" || materialForm.resourceType === "VIDEO") && materialForm.sourceType === "LOCAL" && <label>File<input required type="file" accept={materialForm.resourceType === "PDF" ? ".pdf,application/pdf" : ".mp4,.webm,.mov,video/*"} onChange={(event: ChangeEvent<HTMLInputElement>) => setMaterialFile(event.target.files?.[0] || null)} /><small>PDF up to 20 MB. Video up to 80 MB.</small></label>}<button className="tw-button secondary wide" disabled={busy}><Plus size={14} /> Add material</button></form>}
      </div>
      <div><h5>Self-assessment</h5>{course.requiresAssessment ? course.status === "DRAFT" ? <form className="tw-form" onSubmit={onAddQuestion}><label>Question<textarea rows={3} required value={questionForm.question} onChange={(event) => setQuestionForm({ ...questionForm, question: event.target.value })} /></label><label>Options (one per line)<textarea rows={4} required value={questionForm.options} onChange={(event) => setQuestionForm({ ...questionForm, options: event.target.value })} placeholder={"Option A\nOption B"} /></label><label>Correct option number<input type="number" min="1" max="6" value={String(Number(questionForm.correct) + 1)} onChange={(event) => setQuestionForm({ ...questionForm, correct: String(Math.max(0, Number(event.target.value) - 1)) })} /></label><p className="tw-footnote">The correct answer is stored server-side and is not returned to learners.</p><button className="tw-button secondary wide" disabled={busy}><Plus size={14} /> Add question</button></form> : <p className="tw-readonly"><ShieldCheck size={16} /> Published questions are locked. Create a new version to revise them.</p> : <p className="tw-readonly"><CheckCircle2 size={16} /> This course has no self-assessment.</p>}</div>
    </div>
  </div>;
}
