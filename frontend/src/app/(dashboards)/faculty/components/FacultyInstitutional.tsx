"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  Award,
  BarChart3,
  Bell,
  CheckCircle2,
  Eye,
  Plus,
  Search,
  Settings,
  ShieldCheck,
} from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { KpiCard, Modal, ProgressBarRow, SectionCard, StatusBadge } from "@/components/ui/Primitives";
import {
  asArray,
  csvDownload,
  EmptyState,
  ExportButtons,
  FacultyRecord,
  InlineFeedback,
  num,
  PageHeader,
  str,
} from "./FacultyShared";

/* ─── 19. NAAC Reports and Evidence (LIVE API) ──────────────────────────── */
export function FacultyNaacView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const evidence = asArray(data.naac_evidence);
  const [open, setOpen] = useState(false);
  const [cycleId, setCycleId] = useState("NAAC-C3");
  const [criterion, setCriterion] = useState("Criterion II");
  const [title, setTitle] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim()) {
      setErr("Evidence title is required.");
      return;
    }
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>("/api/faculty/naac", {
        method: "POST",
        body: JSON.stringify({ cycle_id: cycleId, criterion, title: title.trim() }),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Submission failed."));
      } else {
        setOpen(false);
        setTitle("");
        setOk("NAAC evidence submitted for HOD & NAAC Cell review.");
        onUpdated("NAAC evidence submitted.");
      }
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Network error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="NAAC Reports and Evidence"
        subtitle="Submit criterion-linked evidence and track HOD & NAAC Cell verification"
        action={<button type="button" className="btn btn-sm btn-primary" onClick={() => setOpen(true)}><Plus size={13} /> Submit Evidence</button>}
      />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />

      <div className="kpi-grid">
        <KpiCard label="Total Submitted" value={evidence.length} sub="Connected to HOD & NAAC" icon={<Award size={16} />} />
        <KpiCard label="Pending Review" value={evidence.filter((e) => str(e.hod_status) === "Pending").length} sub="Awaiting HOD verification" icon={<ShieldCheck size={16} />} />
        <KpiCard label="Verified / Approved" value={evidence.filter((e) => ["Approved", "Verified"].includes(str(e.hod_status)) || str(e.status) === "Verified").length} sub="Accepted evidence" icon={<CheckCircle2 size={16} />} tone="success" />
      </div>

      <SectionCard title={`Submitted Evidence (${evidence.length})`} subtitle="Live records routed to HOD & NAAC Coordinator">
        {evidence.length === 0 ? (
          <EmptyState title="No evidence submitted yet" description="Use Submit Evidence to contribute supporting records against a NAAC criterion." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Cycle</th><th>Criterion</th><th>Evidence Title</th><th>HOD Status</th><th>NAAC Status</th></tr></thead>
              <tbody>
                {evidence.map((ev) => (
                  <tr key={str(ev.id)}>
                    <td className="tabular">{str(ev.id)}</td>
                    <td className="tabular">{str(ev.cycle_id)}</td>
                    <td><span className="pill info">{str(ev.criterion)}</span></td>
                    <td><strong>{str(ev.title)}</strong></td>
                    <td><StatusBadge value={ev.hod_status || "Pending"} /></td>
                    <td><StatusBadge value={ev.status || "Submitted"} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <Modal open={open} title="Submit NAAC Evidence" onClose={() => setOpen(false)}>
        <form onSubmit={handleSubmit} className="stack" style={{ gap: 12 }}>
          <div className="grid-2">
            <div className="field">
              <label htmlFor="naac-cyc">Assessment Cycle</label>
              <select id="naac-cyc" value={cycleId} onChange={(e) => setCycleId(e.target.value)}>
                <option value="NAAC-C3">NAAC Cycle 3 (2026–27)</option>
                <option value="NAAC-C2">NAAC Cycle 2 (Archive)</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="naac-crit">Criterion</label>
              <select id="naac-crit" value={criterion} onChange={(e) => setCriterion(e.target.value)}>
                <option>Criterion I</option>
                <option>Criterion II</option>
                <option>Criterion III</option>
                <option>Criterion IV</option>
                <option>Criterion V</option>
                <option>Criterion VI</option>
                <option>Criterion VII</option>
              </select>
            </div>
          </div>
          <div className="field">
            <label htmlFor="naac-title">Evidence Title & Metric Description</label>
            <input id="naac-title" value={title} onChange={(e) => setTitle(e.target.value)} required placeholder="e.g., 2.3.1 Student-Centric Learning Workshop Report" />
          </div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Submitting..." : "Submit Evidence"}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

/* ─── 20. Reports ───────────────────────────────────────────────────────── */
export function FacultyReportsView({ data }: { data: FacultyRecord }) {
  const attendance = asArray(data.attendance);
  const marks = asArray(data.internal_marks);
  const assignments = asArray(data.assignments);
  const submissions = asArray(data.submissions);
  const subjects = asArray(data.subjects);

  const [reportType, setReportType] = useState<"attendance" | "marks" | "assignments">("attendance");
  const [subjFilter, setSubjFilter] = useState("All");

  const filteredAtt = useMemo(() => attendance.filter((a) => subjFilter === "All" || str(a.subject_code) === subjFilter), [attendance, subjFilter]);
  const filteredMarks = useMemo(() => marks.filter((m) => subjFilter === "All" || str(m.subject_code) === subjFilter), [marks, subjFilter]);
  const filteredAsn = useMemo(() => assignments.filter((a) => subjFilter === "All" || str(a.subject_code) === subjFilter), [assignments, subjFilter]);

  function exportCsv() {
    if (reportType === "attendance") {
      csvDownload(
        "faculty_attendance_report.csv",
        ["Student", "Subject", "Attended", "Conducted", "Percentage", "Shortage"],
        filteredAtt.map((a) => [str(a.student_id), str(a.subject_code), num(a.attended), num(a.conducted), num(a.percentage), a.shortage ? "Yes" : "No"])
      );
    } else if (reportType === "marks") {
      csvDownload(
        "faculty_internal_marks_report.csv",
        ["Student", "Subject", "Assessment", "Marks", "Max Marks", "Published"],
        filteredMarks.map((m) => [str(m.student_id), str(m.subject_code), str(m.exam), num(m.marks), num(m.max_marks, 30), m.published ? "Yes" : "Draft"])
      );
    } else {
      csvDownload(
        "faculty_assignments_report.csv",
        ["Assignment", "Subject", "Due Date", "Max Marks", "Submissions"],
        filteredAsn.map((a) => [str(a.title), str(a.subject_code), str(a.due_date), num(a.max_marks), submissions.filter((s) => str(s.assignment_id) === str(a.id)).length])
      );
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Reports"
        subtitle="Generate attendance, internal assessment, and assignment reports with CSV export and Print/PDF"
        action={<ExportButtons onCsv={exportCsv} onPrint={() => window.print()} />}
      />

      <div className="row" style={{ gap: 8, flexWrap: "wrap", justifyContent: "space-between" }}>
        <div className="row" style={{ gap: 8 }}>
          <button type="button" className={`btn btn-sm ${reportType === "attendance" ? "btn-primary" : "btn-outline"}`} onClick={() => setReportType("attendance")}>Attendance</button>
          <button type="button" className={`btn btn-sm ${reportType === "marks" ? "btn-primary" : "btn-outline"}`} onClick={() => setReportType("marks")}>Internal Marks</button>
          <button type="button" className={`btn btn-sm ${reportType === "assignments" ? "btn-primary" : "btn-outline"}`} onClick={() => setReportType("assignments")}>Assignments</button>
        </div>
        <select value={subjFilter} onChange={(e) => setSubjFilter(e.target.value)}>
          <option value="All">All Assigned Subjects</option>
          {subjects.map((s) => <option key={str(s.code)} value={str(s.code)}>{str(s.code)}</option>)}
        </select>
      </div>

      {reportType === "attendance" && (
        <SectionCard title={`Attendance Report (${filteredAtt.length} rows)`} subtitle="Live figures against 75% minimum requirement">
          <div className="stack" style={{ gap: 10 }}>
            {filteredAtt.length === 0 ? <EmptyState title="No attendance records" description="No rows match the selected subject." /> : filteredAtt.map((a) => (
              <ProgressBarRow
                key={str(a.id || `${a.student_id}-${a.subject_code}`)}
                label={`${str(a.student_id)} · ${str(a.subject_code)}`}
                valueLabel={`${num(a.attended)}/${num(a.conducted)} (${num(a.percentage)}%)`}
                percent={num(a.percentage)}
                color={num(a.percentage) < 75 ? "var(--color-danger)" : "var(--color-success)"}
              />
            ))}
          </div>
        </SectionCard>
      )}

      {reportType === "marks" && (
        <SectionCard title={`Internal Assessment Report (${filteredMarks.length} rows)`} subtitle="Live mark entries across assigned subjects">
          {filteredMarks.length === 0 ? <EmptyState title="No mark entries" description="No internal mark rows match the filter." /> : (
            <div className="table-wrap">
              <table>
                <thead><tr><th>Student</th><th>Subject</th><th>Assessment</th><th>Marks</th><th>Status</th></tr></thead>
                <tbody>
                  {filteredMarks.map((m) => (
                    <tr key={str(m.id)}>
                      <td className="tabular">{str(m.student_id)}</td>
                      <td>{str(m.subject_code)}</td>
                      <td>{str(m.exam)}</td>
                      <td className="tabular">{num(m.marks)} / {num(m.max_marks, 30)}</td>
                      <td><StatusBadge value={m.published ? "Published" : "Draft"} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </SectionCard>
      )}

      {reportType === "assignments" && (
        <SectionCard title={`Assignment Summary Report (${filteredAsn.length} rows)`} subtitle="Live assignments and submission counts">
          {filteredAsn.length === 0 ? <EmptyState title="No assignments" description="No assignment rows match the filter." /> : (
            <div className="table-wrap">
              <table>
                <thead><tr><th>Assignment</th><th>Subject</th><th>Due Date</th><th>Max Marks</th><th>Submissions</th></tr></thead>
                <tbody>
                  {filteredAsn.map((a) => (
                    <tr key={str(a.id)}>
                      <td><strong>{str(a.title)}</strong></td>
                      <td>{str(a.subject_code)}</td>
                      <td className="tabular">{str(a.due_date)}</td>
                      <td className="tabular">{num(a.max_marks)}</td>
                      <td className="tabular">{submissions.filter((s) => str(s.assignment_id) === str(a.id)).length}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </SectionCard>
      )}
    </div>
  );
}

/* ─── 21. Notifications ─────────────────────────────────────────────────── */
export function FacultyNotificationsView({ data }: { data: FacultyRecord }) {
  const notifs = asArray(data.notifications);
  const [query, setQuery] = useState("");
  const [readIds, setReadIds] = useState<string[]>([]);
  const [selected, setSelected] = useState<FacultyRecord | null>(null);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return notifs;
    return notifs.filter((n) => [n.title, n.message, n.source].some((v) => str(v, "").toLowerCase().includes(q)));
  }, [notifs, query]);

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Notifications"
        subtitle="Academic alerts, assignment activity, timetable updates, exam duties, and NAAC reviews"
        action={
          <button type="button" className="btn btn-sm btn-outline" onClick={() => setReadIds(notifs.map((n) => str(n.id)))}>
            Mark All Read (View)
          </button>
        }
      />
      <SectionCard
        title={`Inbox (${filtered.length})`}
        action={
          <div className="cms-search-box" style={{ display: "flex", width: 230 }}>
            <Search size={14} />
            <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search notifications..." />
          </div>
        }
      >
        {filtered.length === 0 ? (
          <EmptyState title="No notifications" description="You are all caught up." />
        ) : (
          <div className="stack" style={{ gap: 8 }}>
            {filtered.map((n) => {
              const id = str(n.id);
              const isRead = readIds.includes(id);
              return (
                <div
                  key={id}
                  className="list-item"
                  style={{ opacity: isRead ? 0.72 : 1, alignItems: "flex-start" }}
                >
                  <div>
                    <div className="row" style={{ gap: 8 }}>
                      <Bell size={13} />
                      <strong>{str(n.title)}</strong>
                      {!isRead && <span className="pill info">Unread</span>}
                    </div>
                    <p className="text-muted" style={{ margin: "4px 0 0", fontSize: 12.5 }}>{str(n.message)}</p>
                  </div>
                  <div className="row" style={{ gap: 6 }}>
                    <span className="text-muted tabular" style={{ fontSize: 11.5 }}>{str(n.created_at).slice(0, 10)}</span>
                    <button
                      type="button"
                      className="btn btn-sm"
                      onClick={() => {
                        setReadIds((p) => (p.includes(id) ? p : [...p, id]));
                        setSelected(n);
                      }}
                    >
                      <Eye size={12} /> Open
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </SectionCard>

      <Modal open={Boolean(selected)} title={selected ? str(selected.title) : "Notification"} onClose={() => setSelected(null)}>
        {selected && (
          <div className="stack" style={{ gap: 10 }}>
            <p style={{ margin: 0, fontSize: 13.5, lineHeight: 1.5 }}>{str(selected.message)}</p>
            <div className="text-muted tabular" style={{ fontSize: 12 }}>
              Source: {str(selected.source, "System")} · {str(selected.created_at)}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}

/* ─── 22. Settings ──────────────────────────────────────────────────────── */
export function FacultySettingsView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const profile = (data.profile || {}) as FacultyRecord;
  const initialSettings = (data.settings || {}) as FacultyRecord;
  const [emailAlerts, setEmailAlerts] = useState(
    initialSettings.email_alerts !== undefined ? Boolean(initialSettings.email_alerts) : true
  );
  const [evalAlerts, setEvalAlerts] = useState(
    initialSettings.eval_alerts !== undefined ? Boolean(initialSettings.eval_alerts) : true
  );
  const [lang, setLang] = useState(str(initialSettings.language, "English (India)"));
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let cancelled = false;
    boltFetch<FacultyRecord>("/api/faculty/settings")
      .then((res) => {
        if (cancelled || !res || res.ok === false || !res.settings) return;
        const s = res.settings as FacultyRecord;
        if (s.email_alerts !== undefined) setEmailAlerts(Boolean(s.email_alerts));
        if (s.eval_alerts !== undefined) setEvalAlerts(Boolean(s.eval_alerts));
        if (s.language) setLang(str(s.language, "English (India)"));
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSave() {
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>("/api/faculty/settings", {
        method: "PATCH",
        body: JSON.stringify({
          email_alerts: emailAlerts,
          eval_alerts: evalAlerts,
          language: lang,
        }),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Failed to update settings."));
      } else {
        setNotice("Faculty settings saved.");
        onUpdated("Faculty settings saved.");
      }
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Network error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Settings"
        subtitle="Account preferences, notifications, language, and session details"
      />
      <InlineFeedback error={err} success={notice} onClearError={() => setErr("")} onClearSuccess={() => setNotice("")} />

      <div className="grid-2" style={{ alignItems: "start" }}>
        <SectionCard title="Notification & Display Preferences" subtitle="Persisted per faculty account">
          <div className="stack" style={{ gap: 12 }}>
            <label className="row" style={{ justifyContent: "space-between", fontSize: 13.5 }}>
              <span>Assignment submission email alerts</span>
              <input type="checkbox" checked={emailAlerts} onChange={(e) => setEmailAlerts(e.target.checked)} />
            </label>
            <label className="row" style={{ justifyContent: "space-between", fontSize: 13.5 }}>
              <span>Attendance shortage & correction alerts</span>
              <input type="checkbox" checked={evalAlerts} onChange={(e) => setEvalAlerts(e.target.checked)} />
            </label>
            <div className="field">
              <label htmlFor="fac-lang">Language Preference</label>
              <select id="fac-lang" value={lang} onChange={(e) => setLang(e.target.value)}>
                <option>English (India)</option>
                <option>English (US)</option>
              </select>
            </div>
            <button type="button" className="btn btn-sm btn-primary" disabled={busy} onClick={handleSave}>
              <Settings size={13} /> {busy ? "Saving..." : "Save Settings"}
            </button>
          </div>
        </SectionCard>

        <SectionCard title="Account Session Summary" subtitle="Read-only authenticated identity">
          <div className="kv-grid">
            <div><div className="kv-key">Email</div><div className="kv-val">{str(profile.email)}</div></div>
            <div><div className="kv-key">Role</div><div className="kv-val">{str(profile.role, "faculty")}</div></div>
            <div><div className="kv-key">Department</div><div className="kv-val">{str(profile.department_id)}</div></div>
            <div><div className="kv-key">Status</div><div className="kv-val"><StatusBadge value={profile.status || "Active"} /></div></div>
          </div>
          <p className="text-muted" style={{ fontSize: 12.5, marginTop: 12, marginBottom: 0 }}>
            <BarChart3 size={12} style={{ verticalAlign: "middle", marginRight: 4 }} />
            To change your password, open the top-right account menu and select <strong>Reset Password</strong>.
          </p>
        </SectionCard>
      </div>
    </div>
  );
}
