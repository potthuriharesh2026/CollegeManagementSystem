"use client";

import { useRouter } from "next/navigation";
import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  Award,
  BarChart3,
  Bell,
  BookOpen,
  Building2,
  Bus,
  Calendar,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  ClipboardCheck,
  ClipboardList,
  CreditCard,
  FileText,
  FolderKanban,
  GraduationCap,
  HelpCircle,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Menu,
  RefreshCw,
  Search,
  Settings,
  Shield,
  User,
  Users,
  X,
} from "lucide-react";
import { AuthUser, boltFetch, clearSession, getStoredUser, getToken } from "@/services/apiClient";
import { dashboardPathForRole, roleLabel as formatRoleLabel } from "@/config/roles";
import { Modal, prettyKey, renderValue } from "@/components/ui/Primitives";
import ActionForm, { type DashboardAction } from "./ActionForm";
import DataSections from "./DataSections";
export type { ActionField, DashboardAction } from "./ActionForm";
import ApprovalPanel from "@/components/shared/ApprovalPanel";
import V1ResourceWorkspace from "@/components/shared/V1ResourceWorkspace";
import { resolveV1ModuleSpec } from "@/config/v1Modules";
import StudentOverview from "@/app/(dashboards)/student/components/StudentOverview";
import StudentProfile from "@/app/(dashboards)/student/components/StudentProfile";
import StudentAttendance from "@/app/(dashboards)/student/components/StudentAttendance";
import StudentAssignments from "@/app/(dashboards)/student/components/StudentAssignments";
import StudentExams from "@/app/(dashboards)/student/components/StudentExams";
import StudentFees from "@/app/(dashboards)/student/components/StudentFees";
import StudentResults from "@/app/(dashboards)/student/components/StudentResults";
import StudentTransport from "@/app/(dashboards)/student/components/StudentTransport";
import StudentHostel from "@/app/(dashboards)/student/components/StudentHostel";
import StudentLibrary from "@/app/(dashboards)/student/components/StudentLibrary";
import StudentAcademics from "@/app/(dashboards)/student/components/StudentAcademics";
import StudentCertificates from "@/app/(dashboards)/student/components/StudentCertificates";
import StudentNotifications from "@/app/(dashboards)/student/components/StudentNotifications";
import StudentRequests from "@/app/(dashboards)/student/components/StudentRequests";
import StudentSettings from "@/app/(dashboards)/student/components/StudentSettings";
import WeeklyTimetable from "@/components/shared/WeeklyTimetable";
import FacultyOverview from "@/app/(dashboards)/faculty/components/FacultyOverview";
import HodOverview from "@/app/(dashboards)/hod/components/HodOverview";
import ExamControllerOverview from "@/app/(dashboards)/exam-controller/components/ExamControllerOverview";
import AccountantOverview from "@/app/(dashboards)/accountant/components/AccountantOverview";
import AcademicAdminOverview from "@/app/(dashboards)/academic-admin/components/AcademicAdminOverview";
import PrincipalOverview from "@/app/(dashboards)/principal/components/PrincipalOverview";
import NaacOverview from "@/app/(dashboards)/naac/components/NaacOverview";
import LibraryOverview from "@/app/(dashboards)/library/components/LibraryOverview";
import ParentOverview from "@/app/(dashboards)/parent/components/ParentOverview";
import SuperAdminOverview from "@/app/(dashboards)/super-admin/components/SuperAdminOverview";
import NonTeachingOverview from "@/app/(dashboards)/non-teaching/components/NonTeachingOverview";
import FacultyAttendance from "@/app/(dashboards)/faculty/components/FacultyAttendance";
import FacultyModuleView, { CUSTOM_FACULTY_MODULES } from "@/app/(dashboards)/faculty/components/FacultyModuleView";
import HodModuleView, { CUSTOM_HOD_MODULES } from "@/app/(dashboards)/hod/components/HodModuleView";
import AcademicAdminModuleView, { CUSTOM_ACADEMIC_ADMIN_MODULES } from "@/app/(dashboards)/academic-admin/components/AcademicAdminModuleView";
import {
  MODULE_SECTIONS,
  MODULE_ROW_FILTERS,
  REQUEST_MODULES,
  NON_TEACHING_COMMON,
  NON_TEACHING_TRANSPORT,
  NON_TEACHING_HOSTEL,
} from "@/config/moduleScope";

interface Props {
  title: string;
  role: string;
  apiBase: string;
  modules: string[];
  actions?: DashboardAction[];
  moduleEndpoints?: Record<string, string>;
}

function iconForModule(label: string) {
  const s = label.toLowerCase();
  if (s.includes("overview")) return <LayoutDashboard size={15} />;
  if (s.includes("profile")) return <User size={15} />;
  if (s.includes("attendance")) return <ClipboardCheck size={15} />;
  if (s.includes("assignment") || s.includes("task")) return <ClipboardList size={15} />;
  if (s.includes("timetable") || s.includes("calendar") || s.includes("schedule") || s.includes("ptm")) return <Calendar size={15} />;
  if (s.includes("exam") || s.includes("hall") || s.includes("invigilation") || s.includes("seating")) return <Award size={15} />;
  if (s.includes("result") || s.includes("marks") || s.includes("report") || s.includes("analytic")) return <BarChart3 size={15} />;
  if (s.includes("fee") || s.includes("payment") || s.includes("payroll") || s.includes("budget") || s.includes("expense") || s.includes("fine") || s.includes("reconciliation")) return <CreditCard size={15} />;
  if (s.includes("transport")) return <Bus size={15} />;
  if (s.includes("hostel") || s.includes("department") || s.includes("institution")) return <Building2 size={15} />;
  if (s.includes("library") || s.includes("book") || s.includes("journal") || s.includes("subject") || s.includes("syllabus") || s.includes("academic") || s.includes("course")) return <BookOpen size={15} />;
  if (s.includes("certificate") || s.includes("document") || s.includes("evidence") || s.includes("ssr") || s.includes("aqar") || s.includes("naac") || s.includes("iqac")) return <FileText size={15} />;
  if (s.includes("notification") || s.includes("circular") || s.includes("announcement") || s.includes("communication")) return <Bell size={15} />;
  if (s.includes("student") || s.includes("faculty") || s.includes("member") || s.includes("user") || s.includes("staff")) return <Users size={15} />;
  if (s.includes("security") || s.includes("role") || s.includes("audit")) return <Shield size={15} />;
  if (s.includes("setting") || s.includes("config") || s.includes("polic")) return <Settings size={15} />;
  if (s.includes("request") || s.includes("approval") || s.includes("leave") || s.includes("grievance") || s.includes("help")) return <HelpCircle size={15} />;
  return <FolderKanban size={15} />;
}

function groupModules(modules: string[]): { group: string; items: string[] }[] {
  const overview = modules.filter((m) => m.toLowerCase().includes("overview"));
  const system = modules.filter((m) =>
    /(notification|setting|security|audit|report|help|polic|backup|trail)/i.test(m) && !overview.includes(m)
  );
  const mid = modules.filter((m) => !overview.includes(m) && !system.includes(m));
  const half = Math.ceil(mid.length / 2);
  const groups: { group: string; items: string[] }[] = [];
  if (overview.length) groups.push({ group: "Workspace", items: overview });
  if (mid.slice(0, half).length) groups.push({ group: "Core Modules", items: mid.slice(0, half) });
  if (mid.slice(half).length) groups.push({ group: "Operations & Services", items: mid.slice(half) });
  if (system.length) groups.push({ group: "Governance & System", items: system });
  return groups;
}

const NOTIF_ROUTES: [string, string[]][] = [
  ["attendance", ["attendance"]],
  ["assignment", ["assignment"]],
  ["marks", ["marks", "result", "assessment"]],
  ["certificate", ["certificate"]],
  ["leave", ["leave", "attendance"]],
  ["fee", ["fee", "payment", "budget"]],
  ["library", ["library", "book"]],
  ["naac", ["naac", "evidence", "cycle"]],
  ["transport", ["transport", "bus", "route"]],
  ["hostel", ["hostel", "room", "outpass"]],
  ["ptm", ["ptm"]],
  ["enquiry", ["communication", "enquiry", "request"]],
  ["work report", ["work report", "report"]],
  ["task", ["task"]],
  ["course", ["course"]],
  ["subject", ["subject"]],
  ["department", ["department"]],
  ["account", ["user", "account"]],
];

function initialsOf(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  return (parts.length >= 2 ? parts[0][0] + parts[1][0] : (parts[0]?.slice(0, 2) || "CM")).toUpperCase();
}

export default function DashboardShell({ title, role, apiBase, modules, actions = [], moduleEndpoints = {} }: Props) {
  const router = useRouter();
  const [active, setActive] = useState(modules[0] || "Overview");
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [dataEndpoint, setDataEndpoint] = useState("");
  const [academicYear, setAcademicYear] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");
  const [search, setSearch] = useState("");
  const [mobileMenu, setMobileMenu] = useState(false);
  const [collapsedGroups, setCollapsedGroups] = useState<Record<string, boolean>>({});
  const [dropdownOpen, setDropdownOpen] = useState(false);

  const [sessionUser, setSessionUser] = useState<AuthUser | null>(null);
  const [authorized, setAuthorized] = useState(false);
  const [roleNotifs, setRoleNotifs] = useState<Record<string, unknown>[]>([]);
  const [approvalQueue, setApprovalQueue] = useState<Record<string, unknown>[]>([]);
  const [myRequests, setMyRequests] = useState<Record<string, unknown>[]>([]);
  const [showNotifs, setShowNotifs] = useState(false);
  const [showProfile, setShowProfile] = useState(false);
  const [showResetPw, setShowResetPw] = useState(false);
  const [curPw, setCurPw] = useState("");
  const [newPw, setNewPw] = useState("");
  const [confirmPw, setConfirmPw] = useState("");
  const [pwBusy, setPwBusy] = useState(false);
  const [pwErr, setPwErr] = useState("");
  const [pwOk, setPwOk] = useState("");

  useEffect(() => {
    const token = getToken();
    const u = getStoredUser();
    if (!token || !u) {
      clearSession();
      router.replace("/login");
      return;
    }
    if (role !== "shared" && u.role !== role) {
      router.replace(dashboardPathForRole(u.role));
      return;
    }
    setSessionUser(u);
    setAuthorized(true);
  }, [role, router]);

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(""), 4200);
    return () => clearTimeout(t);
  }, [toast]);

  const currentEndpoint = moduleEndpoints[active] || apiBase;
  const roleLabel = formatRoleLabel(role);

  const effectiveModules = useMemo(() => {
    if (role !== "non_teaching_staff") return modules;
    const profile = (data?.profile || {}) as Record<string, unknown>;
    const duties = Array.isArray(profile.duties) ? (profile.duties as string[]) : [];
    const allowed = new Set<string>(NON_TEACHING_COMMON);
    if (duties.includes("transport_incharge")) NON_TEACHING_TRANSPORT.forEach((m) => allowed.add(m));
    if (duties.includes("hostel_warden")) NON_TEACHING_HOSTEL.forEach((m) => allowed.add(m));
    return modules.filter((m) => allowed.has(m));
  }, [modules, role, data]);

  useEffect(() => {
    if (effectiveModules.length && !effectiveModules.includes(active)) {
      setActive(effectiveModules[0]);
    }
  }, [effectiveModules, active]);

  const groups = useMemo(() => groupModules(effectiveModules), [effectiveModules]);

  const load = useCallback(async () => {
    if (!authorized) return;
    setLoading(true);
    setError("");
    try {
      const [res, notifRes, apprRes] = await Promise.all([
        boltFetch<Record<string, unknown>>(currentEndpoint),
        boltFetch<{ notifications?: Record<string, unknown>[] }>(
          `/api/workflows/notifications?role=${encodeURIComponent(role)}`
        ).catch(() => ({ notifications: [] })),
        boltFetch<{ approval_queue?: Record<string, unknown>[]; my_requests?: Record<string, unknown>[] }>(
          "/api/approvals"
        ).catch(() => ({ approval_queue: [], my_requests: [] })),
      ]);
      const institution = (res.institution && typeof res.institution === "object") ? (res.institution as Record<string, unknown>) : null;
      if (institution?.academic_year) setAcademicYear(String(institution.academic_year));
      setData(res);
      setDataEndpoint(currentEndpoint);
      setRoleNotifs(Array.isArray(notifRes.notifications) ? notifRes.notifications : []);
      setApprovalQueue(Array.isArray(apprRes.approval_queue) ? apprRes.approval_queue : []);
      setMyRequests(Array.isArray(apprRes.my_requests) ? apprRes.my_requests : []);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to reach Django-Bolt backend";
      if (/unauthorized/i.test(msg)) {
        clearSession();
        router.replace("/login");
        return;
      }
      setData(null);
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [authorized, currentEndpoint, role, router]);

  useEffect(() => {
    if (authorized) load();
  }, [authorized, load]);

  const profileObj = (data?.profile && typeof data.profile === "object") ? (data.profile as Record<string, unknown>) : null;
  const displayName = String(sessionUser?.name || profileObj?.name || title.replace(" Dashboard", ""));
  const displayEmail = String(sessionUser?.email || profileObj?.email || `${role}@cms.edu`);

  async function handleLogout() {
    try {
      await boltFetch("/api/auth/logout", { method: "POST" });
    } catch {
      // Clear local session even if backend is unreachable
    }
    clearSession();
    router.push("/login");
  }

  async function handleResetPassword(e: React.FormEvent) {
    e.preventDefault();
    setPwErr("");
    setPwOk("");
    if (newPw.length < 6) {
      setPwErr("New password must be at least 6 characters.");
      return;
    }
    if (newPw !== confirmPw) {
      setPwErr("New password and confirm password do not match.");
      return;
    }
    setPwBusy(true);
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/auth/reset-password", {
        method: "POST",
        body: JSON.stringify({ current_password: curPw, new_password: newPw, email: displayEmail }),
      });
      if (res.ok) {
        setPwOk(res.message || "Password updated successfully.");
        setCurPw("");
        setNewPw("");
        setConfirmPw("");
      }
    } catch (err) {
      setPwErr(err instanceof Error ? err.message : "Failed to reset password.");
    } finally {
      setPwBusy(false);
    }
  }

  function toggleNotifs() {
    setShowNotifs((open) => {
      if (!open) load();
      return !open;
    });
  }

  function handleNotificationClick(n: Record<string, unknown>) {
    const text = `${n.source_module ?? ""} ${n.title ?? ""} ${n.message ?? ""}`.toLowerCase();
    setShowNotifs(false);

    for (const [kw, targets] of NOTIF_ROUTES) {
      if (text.includes(kw)) {
        const mod = modules.find((m) => targets.some((t) => m.toLowerCase().includes(t)));
        if (mod) {
          setActive(mod);
          setToast(`Opened ${mod} from notification.`);
          return;
        }
      }
    }
    if (/(admission|graduation|alumni|activity|sports|ncc|nss|cultural|club|health)/.test(text)) {
      router.push("/workflows");
      return;
    }
    load();
  }

  if (!authorized) {
    return (
      <div className="cms-layout" style={{ alignItems: "center", justifyContent: "center" }}>
        <div className="card" style={{ maxWidth: 380, textAlign: "center" }}>
          <h2 className="section-title" style={{ marginBottom: 6 }}>Verifying session permissions</h2>
          <p className="text-muted" style={{ margin: 0 }}>Checking role access for {roleLabel}.</p>
        </div>
      </div>
    );
  }

  const OVERVIEW_MODULE: Record<string, string> = {
    student: "Overview",
    faculty: "Faculty Overview",
    hod: "HOD Overview",
    exam_controller: "Examination Overview",
    accountant: "Financial Overview",
    academic_admin: "Academic Overview",
    principal: "Principal Overview",
    parent: "Parent Overview",
    naac: "NAAC Overview",
    library: "Library Overview",
    super_admin: "Dashboard Overview",
    non_teaching_staff: "Staff Overview",
  };
  const isCustomOverview = OVERVIEW_MODULE[role] === active;

  const isCustomStudentProfile = role === "student" && active === "My Profile";
  const isCustomStudentAttendance = role === "student" && active === "Attendance Management";
  const isCustomStudentAssignments = role === "student" && active === "Assignments and Submissions";
  const isCustomStudentExams = role === "student" && active === "Examination Management";
  const isCustomStudentFees = role === "student" && active === "Fees and Payments";
  const isCustomStudentResults = role === "student" && active === "Results and Marks";
  const isCustomStudentTransport = role === "student" && active === "Transport Management";
  const isCustomStudentHostel = role === "student" && active === "Hostel Management";
  const isCustomStudentLibrary = role === "student" && active === "Library Management";
  const isCustomStudentAcademics = role === "student" && active === "Academic Management";
  const isCustomStudentCertificates = role === "student" && active === "Certificates and Documents";
  const isCustomStudentNotifications = role === "student" && active === "Notifications";
  const isCustomStudentRequests = role === "student" && active === "Requests and Complaints";
  const isCustomStudentSettings = role === "student" && active === "Settings";
  const isFacultyAttendance = role === "faculty" && active === "Attendance Management";
  const isCustomFacultyModule = role === "faculty" && CUSTOM_FACULTY_MODULES.has(active);
  const isCustomHodModule = role === "hod" && CUSTOM_HOD_MODULES.has(active);
  const isCustomAcademicAdminModule = role === "academic_admin" && CUSTOM_ACADEMIC_ADMIN_MODULES.has(active);
  const isWeeklyTimetable =
    active === "Timetable" ||
    active === "Class Timetable" ||
    active === "Department Timetable" ||
    active === "Academic Timetable Management";

  const sectionKeys = MODULE_SECTIONS[role]?.[active];
  const rowFilters = MODULE_ROW_FILTERS[role]?.[active];
  const visibleActions = actions.filter((a) => !a.modules || a.modules.includes(active));
  const showApprovalPanel = (REQUEST_MODULES[role] || []).includes(active);
  const v1Spec = resolveV1ModuleSpec(role, active);
  const moduleDescription = `${active} module of the ${roleLabel} dashboard. This page shows only records and actions for this module.`;
  const moduleScopedData = data
    ? sectionKeys
      ? Object.fromEntries(sectionKeys.map((k) => [k, k in data ? data[k] : []]))
      : data
    : null;

  const commonOverviewProps = {
    data: data || {},
    notifs: roleNotifs,
    navigate: (mod: string) => { setActive(mod); setMobileMenu(false); },
    openProfile: () => setShowProfile(true),
    openNotifs: toggleNotifs,
    refresh: load,
  };

  return (
    <div className="cms-layout">
      <div
        className={`cms-sidebar-overlay ${mobileMenu ? "open" : ""}`}
        onClick={() => setMobileMenu(false)}
      />

      <aside className={`cms-sidebar ${mobileMenu ? "open" : ""}`} aria-label="Dashboard Navigation">
        <div className="cms-sidebar-brand">
          <div className="cms-brand-icon">
            <GraduationCap size={18} />
          </div>
          <div style={{ minWidth: 0, flex: 1 }}>
            <div className="cms-brand-title">College CMS</div>
            <div className="cms-brand-role">{roleLabel}</div>
          </div>
          {mobileMenu && (
            <button type="button" className="btn btn-ghost btn-sm" style={{ color: "#fff" }} onClick={() => setMobileMenu(false)} aria-label="Close navigation">
              <X size={16} />
            </button>
          )}
        </div>

        <nav className="cms-sidebar-nav">
          {groups.map(({ group, items }) => {
            const collapsed = !!collapsedGroups[group];
            return (
              <div key={group}>
                <button
                  type="button"
                  className="cms-nav-group-btn"
                  onClick={() => setCollapsedGroups((p) => ({ ...p, [group]: !p[group] }))}
                  aria-expanded={!collapsed}
                >
                  <span>{group}</span>
                  {collapsed ? <ChevronRight size={13} /> : <ChevronDown size={13} />}
                </button>
                {!collapsed && (
                  <div className="cms-nav-items">
                    {items.map((m) => (
                      <button
                        key={m}
                        type="button"
                        onClick={() => { setActive(m); setMobileMenu(false); }}
                        className={`cms-nav-item ${active === m ? "active" : ""}`}
                      >
                        {iconForModule(m)}
                        <span className="cms-nav-label">{m}</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </nav>

        <div className="cms-sidebar-footer">
          <div style={{ fontSize: 12, fontWeight: 600, color: "#FFFFFF" }}>{displayName}</div>
          <div style={{ fontSize: 11, color: "rgba(226,232,240,0.7)", marginBottom: 10 }}>{displayEmail}</div>
          <button
            type="button"
            className="btn btn-sm"
            style={{ width: "100%", background: "rgba(255,255,255,0.1)", borderColor: "rgba(255,255,255,0.18)", color: "#FFFFFF" }}
            onClick={handleLogout}
          >
            <LogOut size={13} /> Sign Out
          </button>
        </div>
      </aside>

      <div className="cms-main-wrap">
        <header className="cms-topbar">
          <div className="cms-topbar-left">
            <button
              type="button"
              className="cms-mobile-menu-btn"
              onClick={() => setMobileMenu(true)}
              aria-label="Open navigation menu"
            >
              <Menu size={17} />
            </button>
            <div className="cms-breadcrumbs">
              <span>{roleLabel}</span>
              <span>/</span>
              <strong>{active}</strong>
            </div>
          </div>

          <div className="cms-topbar-right">
            <div className="cms-search-box">
              <Search size={14} />
              <input
                type="search"
                placeholder="Search records..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>

            <span className="cms-context-pill tabular">AY {academicYear || "2026–27"}</span>

            <button
              type="button"
              className="cms-icon-btn"
              onClick={load}
              title="Refresh data"
              aria-label="Refresh data"
            >
              <RefreshCw size={15} />
            </button>

            <button
              type="button"
              className="cms-icon-btn"
              onClick={toggleNotifs}
              title="Notifications"
              aria-label="Toggle notifications"
              aria-expanded={showNotifs}
            >
              <Bell size={15} />
              {roleNotifs.length > 0 && (
                <span className="cms-notif-count tabular">{roleNotifs.length}</span>
              )}
            </button>

            <div className="cms-profile-wrap">
              <button
                type="button"
                className="cms-profile-trigger"
                onClick={() => setDropdownOpen((v) => !v)}
                aria-expanded={dropdownOpen}
              >
                <span className="cms-avatar">{initialsOf(displayName)}</span>
                <span className="cms-profile-meta">
                  <div className="cms-profile-name">{displayName}</div>
                  <div className="cms-profile-role">{roleLabel}</div>
                </span>
                <ChevronDown size={14} color="var(--color-text-secondary)" />
              </button>

              {dropdownOpen && (
                <div className="cms-dropdown" onMouseLeave={() => setDropdownOpen(false)}>
                  <div className="cms-dropdown-head">
                    <div style={{ fontWeight: 600, fontSize: 13 }}>{displayName}</div>
                    <div className="text-muted" style={{ fontSize: 11.5 }}>{displayEmail}</div>
                  </div>
                  <button type="button" className="cms-dropdown-item" onClick={() => { setDropdownOpen(false); setShowProfile(true); }}>
                    <User size={14} /> My Profile
                  </button>
                  <button type="button" className="cms-dropdown-item" onClick={() => { setDropdownOpen(false); setPwErr(""); setPwOk(""); setShowResetPw(true); }}>
                    <KeyRound size={14} /> Reset Password
                  </button>
                  <button type="button" className="cms-dropdown-item" onClick={() => {
                    setDropdownOpen(false);
                    const sMod = modules.find((m) => m.toLowerCase().includes("setting"));
                    if (sMod) setActive(sMod);
                    else setShowProfile(true);
                  }}>
                    <Settings size={14} /> Account Settings
                  </button>
                  <button type="button" className="cms-dropdown-item danger" onClick={handleLogout}>
                    <LogOut size={14} /> Logout
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="cms-content">
          {error && (
            <div className="alert alert-err">{error}</div>
          )}

          {loading && (!data || dataEndpoint !== currentEndpoint) ? (
            <div className="stack">
              <div className="card"><div className="skeleton" style={{ width: "45%", height: 28, marginBottom: 10 }} /><div className="skeleton" style={{ width: "70%" }} /></div>
              <div className="kpi-grid">{[1, 2, 3, 4].map((n) => <div key={n} className="kpi-card"><div className="skeleton" style={{ width: "50%" }} /><div className="skeleton" style={{ width: "35%", height: 26 }} /></div>)}</div>
            </div>
          ) : data && dataEndpoint === currentEndpoint ? (
            <>
              {isCustomOverview ? (
                <>
                  {role === "student" && <StudentOverview {...commonOverviewProps} />}
                  {role === "faculty" && <FacultyOverview {...commonOverviewProps} />}
                  {role === "hod" && <HodOverview {...commonOverviewProps} />}
                  {role === "exam_controller" && <ExamControllerOverview {...commonOverviewProps} />}
                  {role === "accountant" && <AccountantOverview {...commonOverviewProps} />}
                  {role === "academic_admin" && <AcademicAdminOverview {...commonOverviewProps} />}
                  {role === "principal" && <PrincipalOverview {...commonOverviewProps} />}
                  {role === "naac" && <NaacOverview {...commonOverviewProps} />}
                  {role === "library" && <LibraryOverview {...commonOverviewProps} />}
                  {role === "parent" && <ParentOverview {...commonOverviewProps} />}
                  {role === "super_admin" && <SuperAdminOverview {...commonOverviewProps} />}
                  {role === "non_teaching_staff" && <NonTeachingOverview {...commonOverviewProps} />}
                </>
              ) : isCustomStudentProfile ? (
                <StudentProfile
                  data={data}
                  onUpdated={(msg) => {
                    setToast(msg);
                    load();
                  }}
                />
              ) : isCustomStudentAttendance ? (
                <StudentAttendance
                  data={data}
                  onUpdated={(msg) => {
                    setToast(msg);
                    load();
                  }}
                />
              ) : isCustomStudentAssignments ? (
                <StudentAssignments
                  data={data}
                  onUpdated={(msg) => {
                    setToast(msg);
                    load();
                  }}
                />
              ) : isCustomStudentExams ? (
                <StudentExams
                  data={data}
                  onUpdated={(msg) => {
                    setToast(msg);
                    load();
                  }}
                />
              ) : isCustomStudentFees ? (
                <StudentFees
                  data={data}
                  onUpdated={(msg) => {
                    setToast(msg);
                    load();
                  }}
                />
              ) : isCustomStudentResults ? (
                <StudentResults
                  data={data}
                  onUpdated={(msg) => {
                    setToast(msg);
                    load();
                  }}
                  navigate={(mod) => setActive(mod)}
                />
              ) : isCustomStudentTransport ? (
                <StudentTransport
                  data={data}
                  onUpdated={(msg) => {
                    setToast(msg);
                    load();
                  }}
                  navigate={(mod) => setActive(mod)}
                />
              ) : isCustomStudentHostel ? (
                <StudentHostel
                  data={data}
                  onUpdated={(msg) => {
                    setToast(msg);
                    load();
                  }}
                  navigate={(mod) => setActive(mod)}
                />
              ) : isCustomStudentLibrary ? (
                <StudentLibrary
                  data={data}
                  onUpdated={(msg) => {
                    setToast(msg);
                    load();
                  }}
                  navigate={(mod) => setActive(mod)}
                />
              ) : isCustomStudentAcademics ? (
                <StudentAcademics data={data} />
              ) : isCustomStudentCertificates ? (
                <StudentCertificates data={data} onUpdated={(msg) => { setToast(msg); load(); }} />
              ) : isCustomStudentNotifications ? (
                <StudentNotifications data={data} onUpdated={(msg) => { setToast(msg); load(); }} navigate={(mod) => setActive(mod)} />
              ) : isCustomStudentRequests ? (
                <StudentRequests data={data} onUpdated={(msg) => { setToast(msg); load(); }} />
              ) : isCustomStudentSettings ? (
                <StudentSettings data={data} onUpdated={(msg) => { setToast(msg); load(); }} navigate={(mod) => setActive(mod)} />
              ) : isFacultyAttendance ? (
                <>
                  <div className="cms-page-head">
                    <div>
                      <h1 className="page-title">{active}</h1>
                      <p className="text-muted" style={{ margin: "2px 0 0" }}>{moduleDescription}</p>
                    </div>
                    <span className="badge">Live Module</span>
                  </div>
                  <FacultyAttendance data={data} onUpdated={(msg) => { setToast(msg); load(); }} />
                </>
              ) : isCustomFacultyModule ? (
                <FacultyModuleView
                  active={active}
                  data={data}
                  onUpdated={(msg) => { setToast(msg); load(); }}
                  navigate={(mod) => setActive(mod)}
                />
              ) : isCustomHodModule ? (
                <HodModuleView
                  active={active}
                  data={data}
                  onUpdated={(msg) => { setToast(msg); load(); }}
                />
              ) : isCustomAcademicAdminModule ? (
                <AcademicAdminModuleView
                  active={active}
                  data={data}
                  onUpdated={(msg) => { setToast(msg); load(); }}
                />
              ) : isWeeklyTimetable ? (
                <div className="stack" style={{ gap: 16 }}>
                  <div className="cms-page-head">
                    <div>
                      <h1 className="page-title">{active}</h1>
                      <p className="text-muted" style={{ margin: "2px 0 0" }}>{moduleDescription}</p>
                    </div>
                    <span className="badge">Live Module</span>
                  </div>
                  {visibleActions.map((a) => (
                    <ActionForm key={a.id} action={a} onDone={(msg) => { setToast(msg); load(); }} />
                  ))}
                  <WeeklyTimetable data={data} subtitle={`${title} · ${active}`} />
                </div>
              ) : v1Spec ? (
                <div className="stack" style={{ gap: 16 }}>
                  {visibleActions.length > 0 && (
                    <div className="stack" style={{ gap: 12 }}>
                      {visibleActions.map((a) => (
                        <ActionForm key={a.id} action={a} onDone={(msg) => { setToast(msg); load(); }} />
                      ))}
                    </div>
                  )}
                  <V1ResourceWorkspace
                    spec={v1Spec}
                    search={search}
                    onUpdated={(msg) => {
                      setToast(msg);
                      load();
                    }}
                  />
                </div>
              ) : (
                <>
                  <div className="cms-page-head">
                    <div>
                      <h1 className="page-title">{active}</h1>
                      <p className="text-muted" style={{ margin: "2px 0 0" }}>{moduleDescription}</p>
                    </div>
                    <span className="badge">Live Module</span>
                  </div>
                  {visibleActions.length > 0 && (
                    <div className="stack" style={{ gap: 12, marginBottom: 4 }}>
                      {visibleActions.map((a) => (
                        <ActionForm key={a.id} action={a} onDone={(msg) => { setToast(msg); load(); }} />
                      ))}
                    </div>
                  )}
                  <DataSections
                    data={moduleScopedData || {}}
                    search={search}
                    sectionKeys={sectionKeys}
                    rowFilters={rowFilters}
                  />
                </>
              )}

              {showApprovalPanel && (
                <ApprovalPanel
                  role={role}
                  queue={approvalQueue}
                  myRequests={myRequests}
                  onChanged={(m) => { setToast(m); load(); }}
                />
              )}
            </>
          ) : null}
        </main>
      </div>

      {toast && (
        <div className="cms-toast" role="status">
          <CheckCircle2 size={16} color="#34D399" />
          <span>{toast}</span>
        </div>
      )}

      <Modal open={showNotifs} title={`Notifications (${roleNotifs.length})`} onClose={() => setShowNotifs(false)}>
        {roleNotifs.length === 0 ? (
          <p className="text-muted" style={{ margin: 0 }}>No notifications for {roleLabel} yet.</p>
        ) : (
          <div className="stack">
            {roleNotifs.map((n, i) => (
              <button
                key={String(n.id ?? i)}
                type="button"
                className="list-item"
                onClick={() => handleNotificationClick(n)}
                style={{ flexDirection: "column", alignItems: "stretch" }}
              >
                <div className="row">
                  <strong style={{ fontSize: 13.5 }}>{String(n.title || "Update")}</strong>
                  {n.source_module ? <span className="badge">{String(n.source_module)}</span> : null}
                </div>
                <div className="text-muted" style={{ fontSize: 12.5 }}>{String(n.message || "")}</div>
                <div className="row" style={{ fontSize: 11.5 }}>
                  <span className="text-muted tabular">{n.created_at ? String(n.created_at) : ""}</span>
                  <span style={{ color: "var(--color-accent)", fontWeight: 600 }}>Open module →</span>
                </div>
              </button>
            ))}
          </div>
        )}
      </Modal>

      <Modal open={showProfile} title="My Profile" onClose={() => setShowProfile(false)}>
        <div className="row" style={{ marginBottom: 18 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <span className="cms-avatar" style={{ width: 44, height: 44, fontSize: 15 }}>{initialsOf(displayName)}</span>
            <div>
              <div style={{ fontWeight: 700, fontSize: 16 }}>{displayName}</div>
              <div className="text-muted">{displayEmail}</div>
            </div>
          </div>
          <span className="pill info">{roleLabel}</span>
        </div>
        <div className="kv-grid">
          {Object.entries({ ...(profileObj || {}), ...(sessionUser || {}), role: roleLabel }).map(([k, v]) => (
            <div key={k}>
              <div className="kv-key">{prettyKey(k)}</div>
              <div className="kv-val">{renderValue(k, v)}</div>
            </div>
          ))}
        </div>
      </Modal>

      <Modal open={showResetPw} title="Reset Account Password" onClose={() => setShowResetPw(false)}>
        <p className="text-muted" style={{ marginTop: 0 }}>Signed in as <strong>{displayEmail}</strong></p>
        {pwErr && <div className="alert alert-err" style={{ marginBottom: 12 }}>{pwErr}</div>}
        {pwOk && <div className="alert alert-ok" style={{ marginBottom: 12 }}>{pwOk}</div>}
        <form onSubmit={handleResetPassword} className="stack">
          <div className="field">
            <label>Current Password</label>
            <input type="password" value={curPw} onChange={(e) => setCurPw(e.target.value)} required />
          </div>
          <div className="field">
            <label>New Password (minimum 6 characters)</label>
            <input type="password" value={newPw} onChange={(e) => setNewPw(e.target.value)} required minLength={6} />
          </div>
          <div className="field">
            <label>Confirm New Password</label>
            <input type="password" value={confirmPw} onChange={(e) => setConfirmPw(e.target.value)} required minLength={6} />
          </div>
          <div className="row" style={{ justifyContent: "flex-end", marginTop: 6 }}>
            <button type="button" className="btn" onClick={() => setShowResetPw(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={pwBusy}>
              {pwBusy ? "Updating..." : "Update Password"}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
