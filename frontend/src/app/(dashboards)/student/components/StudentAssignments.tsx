"use client";

import React, { useMemo, useState } from "react";
import {
  AlertTriangle,
  Award,
  Calendar as CalendarIcon,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Download,
  Eye,
  FileText,
  History,
  Info,
  List,
  Paperclip,
  Printer,
  Search,
  Trash2,
  Upload,
} from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { DonutChart, KpiCard, Modal, ProgressBarRow, SectionCard, StatusBadge } from "@/components/ui/Primitives";

interface StudentAssignmentsProps {
  data: Record<string, unknown>;
  onUpdated: (msg: string) => void;
}

interface PendingAttachment {
  file_name: string;
  mime_type: string;
  size_bytes: number;
  data_url: string;
}

const MONTH_NAMES = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];
const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

function s(v: unknown, fallback = "—"): string {
  if (v === null || v === undefined || v === "") return fallback;
  return String(v);
}

function fmtDate(v: unknown): string {
  if (!v) return "—";
  return String(v).replace("T", " ").replace("Z", " UTC");
}

function fmtBytes(n: unknown): string {
  const bytes = Number(n || 0);
  if (!bytes) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function fileToDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ""));
    reader.onerror = () => reject(new Error("Could not read file"));
    reader.readAsDataURL(file);
  });
}

export default function StudentAssignments({ data, onUpdated }: StudentAssignmentsProps) {
  const kpis = (data.kpis || {}) as Record<string, unknown>;
  const assignments = (Array.isArray(data.assignments) ? data.assignments : []) as Record<string, unknown>[];
  const analytics = (data.analytics || {}) as Record<string, unknown>;
  const bySubject = (Array.isArray(analytics.by_subject) ? analytics.by_subject : []) as Record<string, unknown>[];
  const notifs = (Array.isArray(data.notifications) ? data.notifications : []) as Record<string, unknown>[];

  const subjects = useMemo(
    () => Array.from(new Set(assignments.map((a) => String(a.subject_code || "")))).filter(Boolean).sort(),
    [assignments]
  );
  const semesters = useMemo(
    () => Array.from(new Set(assignments.map((a) => Number(a.semester || 0)))).filter(Boolean).sort((a, b) => a - b),
    [assignments]
  );
  const types = useMemo(
    () => Array.from(new Set(assignments.map((a) => String(a.assignment_type || "Theory Assignment")))).sort(),
    [assignments]
  );

  // Filters & view state
  const [viewMode, setViewMode] = useState<"list" | "calendar">("list");
  const [quickFilter, setQuickFilter] = useState<"all" | "today" | "week" | "next7" | "month" | "overdue">("all");
  const [search, setSearch] = useState("");
  const [subjFilter, setSubjFilter] = useState("ALL");
  const [semFilter, setSemFilter] = useState("ALL");
  const [typeFilter, setTypeFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [sortAsc, setSortAsc] = useState(true);

  const filteredAssignments = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = assignments.filter((a) => {
      if (subjFilter !== "ALL" && String(a.subject_code) !== subjFilter) return false;
      if (semFilter !== "ALL" && String(a.semester) !== semFilter) return false;
      if (typeFilter !== "ALL" && String(a.assignment_type) !== typeFilter) return false;
      if (statusFilter !== "ALL" && String(a.display_status) !== statusFilter) return false;

      const rem = Number(a.days_remaining ?? 0);
      if (quickFilter === "today" && rem !== 0) return false;
      if (quickFilter === "week" && (rem < 0 || rem > 7)) return false;
      if (quickFilter === "next7" && (rem < 0 || rem > 7)) return false;
      if (quickFilter === "month" && (rem < 0 || rem > 30)) return false;
      if (quickFilter === "overdue" && String(a.display_status) !== "Overdue" && !(String(a.display_status) === "Resubmission Required" && rem < 0)) return false;

      if (q && !`${a.title} ${a.subject_code} ${a.subject_name} ${a.faculty_name} ${a.assignment_type}`.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
    return [...list].sort((a, b) => {
      const ad = String(a.effective_due_date || a.due_date || "");
      const bd = String(b.effective_due_date || b.due_date || "");
      return sortAsc ? ad.localeCompare(bd) : bd.localeCompare(ad);
    });
  }, [assignments, search, subjFilter, semFilter, typeFilter, statusFilter, quickFilter, sortAsc]);

  // Calendar state
  const [calYear, setCalYear] = useState(2026);
  const [calMonth, setCalMonth] = useState(11); // December 2026
  const [selectedDate, setSelectedDate] = useState("2026-12-28");

  const calByDate = useMemo(() => {
    const map = new Map<string, Record<string, unknown>[]>();
    for (const a of filteredAssignments) {
      const d = String(a.effective_due_date || a.due_date || "");
      if (!d) continue;
      const arr = map.get(d) || [];
      arr.push(a);
      map.set(d, arr);
    }
    return map;
  }, [filteredAssignments]);

  const calendarCells = useMemo(() => {
    const first = new Date(Date.UTC(calYear, calMonth, 1));
    const days = new Date(Date.UTC(calYear, calMonth + 1, 0)).getUTCDate();
    const offset = (first.getUTCDay() + 6) % 7;
    const out: { iso: string; day: number }[] = [];
    for (let i = 0; i < offset; i += 1) out.push({ iso: "", day: 0 });
    for (let d = 1; d <= days; d += 1) {
      out.push({ iso: `${calYear}-${String(calMonth + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`, day: d });
    }
    return out;
  }, [calYear, calMonth]);

  // Active assignment detail + submission modal
  const [activeId, setActiveId] = useState<string | null>(null);
  const activeAsn = useMemo(
    () => assignments.find((a) => String(a.id) === activeId) || null,
    [assignments, activeId]
  );
  const activeSub = (activeAsn?.submission || null) as Record<string, unknown> | null;
  const activeVersions = (Array.isArray(activeAsn?.versions) ? activeAsn.versions : []) as Record<string, unknown>[];

  // Submission form state
  const [answerText, setAnswerText] = useState("");
  const [remarks, setRemarks] = useState("");
  const [pendingFiles, setPendingFiles] = useState<PendingAttachment[]>([]);
  const [subErr, setSubErr] = useState("");
  const [subBusy, setSubBusy] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [previewUrl, setPreviewUrl] = useState<{ name: string; mime: string; url: string } | null>(null);

  function openAssignment(a: Record<string, unknown>) {
    const sub = (a.submission || null) as Record<string, unknown> | null;
    setActiveId(String(a.id));
    setAnswerText(sub ? String(sub.answer_text || "") : "");
    setRemarks("");
    setPendingFiles([]);
    setSubErr("");
    setConfirmOpen(false);
  }

  async function handleFilePick(e: React.ChangeEvent<HTMLInputElement>) {
    const files = Array.from(e.target.files || []);
    e.target.value = "";
    if (!files.length || !activeAsn) return;
    setSubErr("");

    const allowedExts = new Set(
      (Array.isArray(activeAsn.allowed_formats) ? activeAsn.allowed_formats : ["pdf", "docx", "png", "jpg"]).map((x) =>
        String(x).toLowerCase()
      )
    );
    if (!activeAsn.allow_zip) allowedExts.delete("zip");
    const maxMb = Number(activeAsn.max_file_mb ?? 5);
    const maxBytes = maxMb * 1024 * 1024;
    const maxAtts = Number(activeAsn.max_attachments ?? 3);

    if (pendingFiles.length + files.length > maxAtts) {
      setSubErr(`Maximum ${maxAtts} attachment(s) allowed.`);
      return;
    }

    const nextList: PendingAttachment[] = [];
    for (const f of files) {
      const ext = f.name.split(".").pop()?.toLowerCase() || "";
      if (!allowedExts.has(ext)) {
        setSubErr(`'${f.name}' is not allowed. Accepted: ${Array.from(allowedExts).join(", ").toUpperCase()}.`);
        return;
      }
      if (f.size > maxBytes) {
        setSubErr(`'${f.name}' exceeds ${maxMb} MB limit.`);
        return;
      }
      const dataUrl = await fileToDataUrl(f);
      nextList.push({ file_name: f.name, mime_type: f.type || "application/octet-stream", size_bytes: f.size, data_url: dataUrl });
    }
    setPendingFiles((prev) => [...prev, ...nextList]);
  }

  async function inspectStoredFile(fileId: string, fallbackName: string) {
    try {
      const res = await boltFetch<{ ok: boolean; file?: Record<string, unknown> }>(`/api/student/assignments/file/${fileId}`);
      if (res.ok && res.file && typeof res.file.data_url === "string") {
        setPreviewUrl({
          name: String(res.file.file_name || fallbackName),
          mime: String(res.file.mime_type || "application/pdf"),
          url: res.file.data_url,
        });
      } else {
        setSubErr("Preview is only available for files uploaded in this session.");
      }
    } catch (err) {
      setSubErr(err instanceof Error ? err.message : "Could not load attachment.");
    }
  }

  async function executeSubmit() {
    if (!activeAsn) return;
    setConfirmOpen(false);
    setSubErr("");
    setSubBusy(true);
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/assignments/submit", {
        method: "POST",
        body: JSON.stringify({
          assignment_id: String(activeAsn.id),
          notes: remarks.trim(),
          answer_text: answerText.trim(),
          attachments: pendingFiles,
        }),
      });
      setPendingFiles([]);
      setRemarks("");
      onUpdated(res.message || "Assignment submitted successfully.");
    } catch (err) {
      setSubErr(err instanceof Error ? err.message : "Submission failed.");
    } finally {
      setSubBusy(false);
    }
  }

  function exportReportCsv() {
    const rows = [
      ["Assignment ID", "Title", "Subject", "Type", "Due Date", "Max Marks", "Status", "Published Marks"],
      ...assignments.map((a) => {
        const sub = (a.submission || null) as Record<string, unknown> | null;
        return [
          a.id,
          a.title,
          `${a.subject_code} - ${a.subject_name}`,
          a.assignment_type,
          a.effective_due_date,
          a.max_marks,
          a.display_status,
          sub && sub.published && sub.marks !== null ? sub.marks : "Pending/Unpublished",
        ].map((v) => `"${String(v ?? "").replace(/"/g, '""')}"`);
      }),
    ];
    const blob = new Blob([rows.map((r) => r.join(",")).join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `assignment_progress_${new Date().toISOString().slice(0, 10)}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  }

  const totalCnt = Number(kpis.total ?? 0);
  const compPct = Number(kpis.completion_pct ?? 0);

  return (
    <div className="stack" style={{ gap: 18 }}>
      <div className="cms-page-head">
        <div>
          <h1 className="page-title">Assignments & Submissions</h1>
          <p className="text-muted" style={{ margin: "2px 0 0" }}>
            Enrolled coursework, multi-version submissions, faculty rubrics & published evaluations
          </p>
        </div>
        <div className="row" style={{ gap: 8 }}>
          <button type="button" className="btn btn-sm btn-outline" onClick={exportReportCsv}>
            <Download size={13} /> Export Report
          </button>
          <button type="button" className="btn btn-sm btn-outline" onClick={() => window.print()}>
            <Printer size={13} /> Print
          </button>
        </div>
      </div>

      {/* Overview KPIs */}
      <section className="kpi-grid">
        <KpiCard label="Total Assigned" value={totalCnt} sub={`${compPct}% submitted`} icon={<FileText size={16} />} />
        <KpiCard label="Pending / Action" value={s(kpis.pending, "0")} sub="Awaiting submission/resubmit" tone={Number(kpis.pending ?? 0) > 0 ? "default" : "success"} icon={<Clock size={16} />} />
        <KpiCard label="Submitted" value={s(kpis.submitted, "0")} sub={`${s(kpis.on_time, "0")} on-time · ${s(kpis.late, "0")} late`} tone="success" icon={<CheckCircle2 size={16} />} />
        <KpiCard label="Evaluated (Published)" value={s(kpis.evaluated, "0")} sub="Marks released by faculty" icon={<Award size={16} />} />
        <KpiCard label="Overdue" value={s(kpis.overdue, "0")} sub="Past deadline" tone={Number(kpis.overdue ?? 0) > 0 ? "danger" : "success"} icon={<AlertTriangle size={16} />} />
        <KpiCard label="Due Within 7 Days" value={s(kpis.upcoming_deadlines, "0")} sub="Upcoming deadlines" icon={<CalendarIcon size={16} />} />
      </section>

      {/* Completion & Notifications */}
      <div className="grid-2">
        <SectionCard title="Submission Progress & Subject Analytics" subtitle="Performance metrics reflect published evaluations only">
          <div className="stack" style={{ gap: 12 }}>
            <DonutChart
              percent={compPct}
              color="var(--color-primary)"
              label="Overall Submission Completion"
              sub={`${s(kpis.submitted, "0")} of ${totalCnt} assignments submitted · ${s(kpis.evaluated, "0")} evaluated`}
            />
            {bySubject.map((sb) => (
              <ProgressBarRow
                key={s(sb.subject_code)}
                label={`${s(sb.subject_code)} · ${s(sb.submitted)}/${s(sb.total)} submitted`}
                valueLabel={sb.avg_published_pct !== null && sb.avg_published_pct !== undefined ? `Avg ${sb.avg_published_pct}% (Published)` : "Awaiting publication"}
                percent={Number(sb.total) ? Math.round((Number(sb.submitted) / Number(sb.total)) * 100) : 0}
                color="var(--color-accent)"
              />
            ))}
          </div>
        </SectionCard>

        <SectionCard title={`Assignment Notifications (${notifs.length})`} subtitle="Deadlines, resubmission requests & published feedback">
          {notifs.length === 0 ? (
            <p className="text-muted" style={{ margin: 0 }}>No pending assignment alerts.</p>
          ) : (
            <div className="stack" style={{ gap: 8, maxHeight: 280, overflowY: "auto" }}>
              {notifs.map((n) => {
                const sev = s(n.severity, "info");
                const cls = sev === "danger" ? "alert alert-err" : sev === "ok" ? "alert alert-ok" : "alert";
                return (
                  <div key={s(n.id)} className={cls} style={{ justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                    <div>
                      <strong style={{ fontSize: 13 }}>{s(n.title)}</strong>
                      <div className="text-muted" style={{ fontSize: 12 }}>{s(n.message)}</div>
                    </div>
                    <button
                      type="button"
                      className="btn btn-sm btn-outline"
                      onClick={() => {
                        const target = assignments.find((x) => String(x.id) === String(n.assignment_id));
                        if (target) openAssignment(target);
                      }}
                    >
                      Open
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </SectionCard>
      </div>

      {/* Filters, Quick Chips & View Switch */}
      <SectionCard
        title={`Assignments (${filteredAssignments.length})`}
        subtitle="Filter by subject, semester, category, status, or deadline window"
        action={
          <div className="row" style={{ gap: 6 }}>
            <button type="button" className={`btn btn-sm ${viewMode === "list" ? "btn-primary" : ""}`} onClick={() => setViewMode("list")}>
              <List size={13} /> List
            </button>
            <button type="button" className={`btn btn-sm ${viewMode === "calendar" ? "btn-primary" : ""}`} onClick={() => setViewMode("calendar")}>
              <CalendarIcon size={13} /> Calendar
            </button>
          </div>
        }
      >
        <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginBottom: 12 }}>
          {(
            [
              ["all", "All"],
              ["today", "Today"],
              ["week", "This Week"],
              ["next7", "Next 7 Days"],
              ["month", "This Month"],
              ["overdue", "Overdue"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              className={`btn btn-sm ${quickFilter === key ? "btn-primary" : "btn-outline"}`}
              onClick={() => setQuickFilter(key)}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="form-grid" style={{ marginBottom: 14 }}>
          <div className="field">
            <label>Search Title / Subject / Faculty</label>
            <div className="cms-search-box" style={{ display: "flex", width: "100%" }}>
              <Search size={14} />
              <input type="search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search assignments..." />
            </div>
          </div>
          <div className="field">
            <label>Subject</label>
            <select value={subjFilter} onChange={(e) => setSubjFilter(e.target.value)}>
              <option value="ALL">All Enrolled Subjects</option>
              {subjects.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
          <div className="field">
            <label>Semester</label>
            <select value={semFilter} onChange={(e) => setSemFilter(e.target.value)}>
              <option value="ALL">All</option>
              {semesters.map((sm) => <option key={sm} value={String(sm)}>Semester {sm}</option>)}
            </select>
          </div>
          <div className="field">
            <label>Type</label>
            <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
              <option value="ALL">All Types</option>
              {types.map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
          </div>
          <div className="field">
            <label>Status</label>
            <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="ALL">All Statuses</option>
              {["New", "Pending", "In Progress", "Submitted", "Resubmission Required", "Evaluated", "Overdue", "Closed"].map((st) => (
                <option key={st} value={st}>{st}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>Due Date Sort</label>
            <button type="button" className="btn btn-outline" onClick={() => setSortAsc((v) => !v)}>
              {sortAsc ? "Earliest Due First ↑" : "Latest Due First ↓"}
            </button>
          </div>
        </div>

        {viewMode === "list" ? (
          filteredAssignments.length === 0 ? (
            <p className="text-muted" style={{ textAlign: "center", padding: "18px 0" }}>No assignments match your filters.</p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Assignment</th>
                    <th>Subject</th>
                    <th>Faculty</th>
                    <th>Type</th>
                    <th>Assigned</th>
                    <th>Due Date</th>
                    <th>Max Marks</th>
                    <th>Status</th>
                    <th style={{ textAlign: "right" }}>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredAssignments.map((a) => {
                    const rem = Number(a.days_remaining ?? 0);
                    const sub = (a.submission || null) as Record<string, unknown> | null;
                    const pubMarks = sub && sub.published && sub.marks !== null ? `${sub.marks}/${a.max_marks}` : `${a.max_marks}`;
                    return (
                      <tr key={s(a.id)}>
                        <td>
                          <strong>{s(a.title)}</strong>
                          <div className="text-muted" style={{ fontSize: 11.5 }}>
                            {rem >= 0 ? `${rem} day(s) remaining` : `${Math.abs(rem)} day(s) past due`}
                            {a.allow_resubmission ? " · Resubmission allowed" : ""}
                          </div>
                        </td>
                        <td><strong>{s(a.subject_code)}</strong> · {s(a.subject_name)}</td>
                        <td>{s(a.faculty_name)}</td>
                        <td><span className="badge">{s(a.assignment_type, "Theory")}</span></td>
                        <td className="tabular">{s(a.assigned_date)}</td>
                        <td className="tabular">{s(a.effective_due_date)}</td>
                        <td className="tabular">{pubMarks}</td>
                        <td><StatusBadge value={a.display_status} /></td>
                        <td style={{ textAlign: "right" }}>
                          <button type="button" className="btn btn-sm btn-primary" onClick={() => openAssignment(a)}>
                            <Eye size={13} /> {a.can_submit ? (sub ? "View / Resubmit" : "View / Submit") : "View Details"}
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )
        ) : (
          <div className="grid-2" style={{ gap: 16, alignItems: "start" }}>
            <div>
              <div className="row" style={{ marginBottom: 10 }}>
                <button type="button" className="btn btn-sm" onClick={() => {
                  if (calMonth === 0) { setCalMonth(11); setCalYear((y) => y - 1); } else setCalMonth((m) => m - 1);
                }}><ChevronLeft size={14} /></button>
                <strong>{MONTH_NAMES[calMonth]} {calYear}</strong>
                <button type="button" className="btn btn-sm" onClick={() => {
                  if (calMonth === 11) { setCalMonth(0); setCalYear((y) => y + 1); } else setCalMonth((m) => m + 1);
                }}><ChevronRight size={14} /></button>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(7, minmax(0, 1fr))", gap: 6, marginBottom: 6 }}>
                {WEEKDAYS.map((w) => <div key={w} className="text-muted" style={{ textAlign: "center", fontSize: 11.5 }}>{w}</div>)}
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(7, minmax(0, 1fr))", gap: 6 }}>
                {calendarCells.map((c, idx) => {
                  if (!c.iso) return <div key={`e-${idx}`} />;
                  const items = calByDate.get(c.iso) || [];
                  const hasOverdue = items.some((x) => x.display_status === "Overdue" || x.display_status === "Resubmission Required");
                  return (
                    <button
                      key={c.iso}
                      type="button"
                      onClick={() => setSelectedDate(c.iso)}
                      style={{
                        minHeight: 48,
                        borderRadius: 8,
                        padding: 4,
                        border: selectedDate === c.iso ? "2px solid var(--color-primary)" : "1px solid var(--color-border)",
                        background: items.length ? (hasOverdue ? "#FEE2E2" : "#E0F2FE") : "var(--color-surface)",
                        cursor: "pointer",
                      }}
                    >
                      <div className="tabular" style={{ fontSize: 12.5, fontWeight: 600 }}>{c.day}</div>
                      {items.length > 0 && <div style={{ fontSize: 10.5, fontWeight: 700, color: "var(--color-primary)" }}>{items.length} due</div>}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="card" style={{ padding: 14, background: "var(--color-bg)" }}>
              <strong style={{ fontSize: 13.5, display: "block", marginBottom: 10 }}>Deadlines on {selectedDate}</strong>
              {(calByDate.get(selectedDate) || []).length === 0 ? (
                <p className="text-muted" style={{ margin: 0 }}>No assignments due on {selectedDate}.</p>
              ) : (
                <div className="stack" style={{ gap: 8 }}>
                  {(calByDate.get(selectedDate) || []).map((a) => (
                    <div key={s(a.id)} className="list-item" style={{ background: "var(--color-surface)" }}>
                      <div>
                        <strong>{s(a.title)}</strong>
                        <div className="text-muted" style={{ fontSize: 12 }}>{s(a.subject_code)} · {s(a.assignment_type)}</div>
                      </div>
                      <div className="row" style={{ gap: 8 }}>
                        <StatusBadge value={a.display_status} />
                        <button type="button" className="btn btn-sm btn-outline" onClick={() => openAssignment(a)}>Open</button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </SectionCard>

      {/* Assignment Details, Submission, Version History & Evaluation Modal */}
      <Modal
        open={!!activeAsn}
        title={activeAsn ? `${s(activeAsn.subject_code)} · ${s(activeAsn.title)}` : "Assignment Details"}
        onClose={() => setActiveId(null)}
      >
        {activeAsn && (
          <div className="stack" style={{ gap: 14 }}>
            <div className="kv-grid">
              <div><div className="kv-key">Subject & Faculty</div><div className="kv-val">{s(activeAsn.subject_name)} ({s(activeAsn.faculty_name)})</div></div>
              <div><div className="kv-key">Type & Mode</div><div className="kv-val">{s(activeAsn.assignment_type)} · {s(activeAsn.submission_mode, "File + Text")}</div></div>
              <div><div className="kv-key">Due Date</div><div className="kv-val">{s(activeAsn.effective_due_date)} ({Number(activeAsn.days_remaining) >= 0 ? `${activeAsn.days_remaining}d left` : "Past due"})</div></div>
              <div><div className="kv-key">Status</div><div className="kv-val"><StatusBadge value={activeAsn.display_status} /></div></div>
              <div><div className="kv-key">Allowed Formats</div><div className="kv-val">{Array.isArray(activeAsn.allowed_formats) ? activeAsn.allowed_formats.join(", ").toUpperCase() : "PDF, DOCX"} (max {s(activeAsn.max_file_mb, "5")} MB)</div></div>
              <div><div className="kv-key">Policy</div><div className="kv-val">{activeAsn.allow_resubmission ? "Resubmission OK" : "Single attempt"} · {activeAsn.allow_late ? "Late allowed" : "Strict deadline"}</div></div>
            </div>

            <div className="card" style={{ padding: 12, background: "var(--color-bg)" }}>
              <strong style={{ fontSize: 12.5 }}>Instructions & Description</strong>
              <p className="text-muted" style={{ margin: "4px 0 6px", fontSize: 13 }}>{s(activeAsn.instructions)}</p>
              <p style={{ margin: 0, fontSize: 13 }}>{s(activeAsn.description)}</p>
              {Array.isArray(activeAsn.rubric) && activeAsn.rubric.length > 0 && (
                <div style={{ marginTop: 10 }}>
                  <strong style={{ fontSize: 12 }}>Evaluation Rubric ({s(activeAsn.max_marks)} Marks):</strong>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 4 }}>
                    {(activeAsn.rubric as Record<string, unknown>[]).map((rb, idx) => (
                      <span key={idx} className="badge">{s(rb.criterion)}: {s(rb.max_marks)}m</span>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Evaluation & Feedback (Only when Faculty published OR Resubmission Required) */}
            {activeSub && (
              <div className="card" style={{ padding: 12, borderLeft: "3px solid var(--color-accent)" }}>
                <div className="row" style={{ marginBottom: 6 }}>
                  <strong style={{ fontSize: 13 }}>Latest Submission · {s(activeSub.id)} (v{s(activeSub.version, "1")})</strong>
                  <div className="row" style={{ gap: 6 }}>
                    {Boolean(activeSub.is_late) && <span className="pill warn">Late</span>}
                    <StatusBadge value={activeSub.evaluation_status || activeSub.status} />
                  </div>
                </div>
                <div className="text-muted" style={{ fontSize: 12 }}>Submitted: {fmtDate(activeSub.submitted_at)}</div>

                {Boolean(activeSub.published) && activeSub.marks !== null && (
                  <div className="alert alert-ok" style={{ marginTop: 8, flexDirection: "column", alignItems: "flex-start" }}>
                    <strong>Published Result: {s(activeSub.marks)} / {s(activeAsn.max_marks)} {activeSub.grade ? `(Grade ${activeSub.grade})` : ""}</strong>
                    <div>{s(activeSub.feedback, "Evaluated by faculty.")}</div>
                    {Array.isArray(activeSub.rubric_scores) && (
                      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 4 }}>
                        {(activeSub.rubric_scores as Record<string, unknown>[]).map((rs, i) => (
                          <span key={i} className="badge">{s(rs.criterion)}: {s(rs.score)}/{s(rs.max_marks)}</span>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {activeSub.status === "Resubmission Required" && activeSub.feedback ? (
                  <div className="alert alert-err" style={{ marginTop: 8 }}>
                    <span><strong>Faculty Correction Request:</strong> {s(activeSub.feedback)}</span>
                  </div>
                ) : null}

                {!activeSub.published && activeSub.status !== "Resubmission Required" && (
                  <div className="alert" style={{ marginTop: 8 }}>
                    <Info size={14} />
                    <span>Evaluation Status: <strong>{s(activeSub.evaluation_status, "Submitted")}</strong> — Marks & private faculty remarks remain hidden until published.</span>
                  </div>
                )}
              </div>
            )}

            {/* Submission / Resubmission Form */}
            {Boolean(activeAsn.can_submit) && (
              <div className="card" style={{ padding: 12 }}>
                <strong style={{ fontSize: 13, display: "block", marginBottom: 8 }}>
                  {activeSub ? "Resubmit Updated Work (Retains Previous Versions)" : "Submit Assignment"}
                </strong>
                {subErr && <div className="alert alert-err" style={{ marginBottom: 8 }}>{subErr}</div>}

                <div className="stack" style={{ gap: 10 }}>
                  <div className="field">
                    <label>Answer Text (Optional / Text Response)</label>
                    <textarea rows={2} value={answerText} onChange={(e) => setAnswerText(e.target.value)} placeholder="Type your solution summary or inline answer..." />
                  </div>
                  <div className="field">
                    <label>Remarks for Faculty</label>
                    <input value={remarks} onChange={(e) => setRemarks(e.target.value)} placeholder="e.g. Attached final BCNF PDF diagram" />
                  </div>
                  <div className="field">
                    <label>Attach Files</label>
                    <input type="file" multiple onChange={handleFilePick} />
                  </div>

                  {pendingFiles.length > 0 && (
                    <div className="stack" style={{ gap: 6 }}>
                      {pendingFiles.map((pf, idx) => (
                        <div key={idx} className="list-item" style={{ padding: "6px 10px" }}>
                          <span style={{ fontSize: 12.5 }}><Paperclip size={12} /> {pf.file_name} ({fmtBytes(pf.size_bytes)})</span>
                          <div className="row" style={{ gap: 6 }}>
                            {(pf.mime_type.startsWith("image/") || pf.mime_type === "application/pdf") && (
                              <button type="button" className="btn btn-sm btn-outline" onClick={() => setPreviewUrl({ name: pf.file_name, mime: pf.mime_type, url: pf.data_url })}>Preview</button>
                            )}
                            <button type="button" className="btn btn-sm" onClick={() => setPendingFiles((p) => p.filter((_, i) => i !== idx))}><Trash2 size={12} /></button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}

                  {!confirmOpen ? (
                    <div className="row" style={{ justifyContent: "flex-end" }}>
                      <button type="button" className="btn btn-primary btn-sm" disabled={subBusy} onClick={() => setConfirmOpen(true)}>
                        <Upload size={13} /> {activeSub ? "Review & Resubmit" : "Review & Submit"}
                      </button>
                    </div>
                  ) : (
                    <div className="alert" style={{ justifyContent: "space-between", alignItems: "center" }}>
                      <span>Confirm final submission of {pendingFiles.length} file(s)? Previous versions remain preserved.</span>
                      <div className="row" style={{ gap: 6 }}>
                        <button type="button" className="btn btn-sm" onClick={() => setConfirmOpen(false)}>Back</button>
                        <button type="button" className="btn btn-sm btn-primary" disabled={subBusy} onClick={executeSubmit}>
                          {subBusy ? "Submitting..." : "Confirm Submit"}
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Immutable Version History */}
            {activeVersions.length > 0 && (
              <div>
                <strong style={{ fontSize: 13, display: "flex", alignItems: "center", gap: 6, marginBottom: 6 }}>
                  <History size={14} /> Submission Version History ({activeVersions.length})
                </strong>
                <div className="stack" style={{ gap: 6 }}>
                  {activeVersions.map((ver) => {
                    const files = Array.isArray(ver.files) ? (ver.files as Record<string, unknown>[]) : [];
                    return (
                      <div key={s(ver.id)} className="list-item" style={{ flexDirection: "column", alignItems: "stretch", gap: 4 }}>
                        <div className="row">
                          <strong>Version {s(ver.version)} {Boolean(ver.is_late) && <span className="pill warn">Late</span>}</strong>
                          <span className="text-muted tabular" style={{ fontSize: 11.5 }}>{fmtDate(ver.submitted_at)}</span>
                        </div>
                        <div className="text-muted" style={{ fontSize: 12 }}>{s(ver.notes)}</div>
                        {ver.answer_text ? <div style={{ fontSize: 12 }}>{s(ver.answer_text)}</div> : null}
                        {files.length > 0 && (
                          <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                            {files.map((fl) => (
                              <button
                                key={s(fl.id)}
                                type="button"
                                className="btn btn-sm btn-outline"
                                onClick={() => inspectStoredFile(s(fl.id), s(fl.file_name))}
                              >
                                <Paperclip size={11} /> {s(fl.file_name)} ({fmtBytes(fl.size_bytes)})
                              </button>
                            ))}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        )}
      </Modal>

      {/* File Preview Modal */}
      <Modal open={!!previewUrl} title={previewUrl ? previewUrl.name : "Preview"} onClose={() => setPreviewUrl(null)}>
        {previewUrl && (
          previewUrl.mime.startsWith("image/") ? (
            <img src={previewUrl.url} alt={previewUrl.name} style={{ maxWidth: "100%", maxHeight: 400, objectFit: "contain" }} />
          ) : (
            <iframe src={previewUrl.url} title={previewUrl.name} style={{ width: "100%", height: 400, border: "1px solid var(--color-border)" }} />
          )
        )}
      </Modal>
    </div>
  );
}
