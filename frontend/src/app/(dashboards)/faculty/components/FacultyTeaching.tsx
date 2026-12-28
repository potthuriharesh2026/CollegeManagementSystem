"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  CheckCircle2,
  ClipboardCheck,
  Eye,
  FilePlus2,
  FileText,
  FlaskConical,
  Plus,
  Search,
  Send,
  Upload,
} from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { DonutChart, KpiCard, Modal, ProgressBarRow, SectionCard, StatusBadge } from "@/components/ui/Primitives";
import {
  asArray,
  ConfirmDialog,
  EmptyState,
  FacultyRecord,
  InlineFeedback,
  num,
  PageHeader,
  str,
} from "./FacultyShared";

/* ─── 8. Assignment Management (LIVE APIs) ──────────────────────────────── */
export function FacultyAssignmentsView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const subjects = asArray(data.subjects);
  const assignments = asArray(data.assignments);
  const submissions = asArray(data.submissions);

  const [tab, setTab] = useState<"assignments" | "submissions">("assignments");
  const [query, setQuery] = useState("");
  const [subjFilter, setSubjFilter] = useState("All");
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");
  const [busy, setBusy] = useState(false);

  // Create Assignment Modal
  const [createOpen, setCreateOpen] = useState(false);
  const [cSubj, setCSubj] = useState(str(subjects[0]?.code, "CS501"));
  const [cTitle, setCTitle] = useState("");
  const [cType, setCType] = useState("Theory Assignment");
  const [cDue, setCDue] = useState("2027-01-15");
  const [cMax, setCMax] = useState("20");
  const [cSection, setCSection] = useState("A");
  const [cInstructions, setCInstructions] = useState("");
  const [cAllowResub, setCAllowResub] = useState(true);
  const [cAllowLate, setCAllowLate] = useState(false);

  // Evaluate Submission Modal
  const [evalTarget, setEvalTarget] = useState<FacultyRecord | null>(null);
  const [eStatus, setEStatus] = useState<"Evaluated" | "Resubmission Required">("Evaluated");
  const [eMarks, setEMarks] = useState("");
  const [eGrade, setEGrade] = useState("A");
  const [eFeedback, setEFeedback] = useState("");
  const [ePublish, setEPublish] = useState(true);
  const [eResubDate, setEResubDate] = useState("2027-01-20");

  const asnById = useMemo(() => new Map(assignments.map((a) => [str(a.id), a])), [assignments]);

  const filteredAssignments = useMemo(() => {
    const q = query.trim().toLowerCase();
    return assignments.filter((a) => {
      if (subjFilter !== "All" && str(a.subject_code) !== subjFilter) return false;
      if (!q) return true;
      return [a.title, a.subject_code, a.assignment_type].some((v) => str(v, "").toLowerCase().includes(q));
    });
  }, [assignments, query, subjFilter]);

  const filteredSubmissions = useMemo(() => {
    const q = query.trim().toLowerCase();
    return submissions.filter((s) => {
      const asn = asnById.get(str(s.assignment_id));
      if (subjFilter !== "All" && str(asn?.subject_code) !== subjFilter) return false;
      if (!q) return true;
      return [s.student_id, s.status, asn?.title, asn?.subject_code].some((v) => str(v, "").toLowerCase().includes(q));
    });
  }, [submissions, asnById, query, subjFilter]);

  const pendingEvals = submissions.filter((s) => s.marks === null || s.marks === undefined).length;
  const evaluatedCount = submissions.length - pendingEvals;

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!cTitle.trim()) {
      setErr("Assignment title is required.");
      return;
    }
    const maxM = Number(cMax);
    if (!Number.isFinite(maxM) || maxM <= 0) {
      setErr("Maximum marks must be a positive number.");
      return;
    }
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>("/api/faculty/assignments", {
        method: "POST",
        body: JSON.stringify({
          subject_code: cSubj,
          title: cTitle.trim(),
          assignment_type: cType,
          due_date: cDue,
          max_marks: maxM,
          section: cSection,
          instructions: cInstructions.trim(),
          allow_resubmission: cAllowResub,
          allow_late: cAllowLate,
        }),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Failed to create assignment."));
      } else {
        setCreateOpen(false);
        setCTitle("");
        setCInstructions("");
        setOk(`Assignment "${cTitle.trim()}" published to ${cSubj}.`);
        onUpdated(`Assignment "${cTitle.trim()}" published.`);
      }
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Network error");
    } finally {
      setBusy(false);
    }
  }

  function openEvaluate(sub: FacultyRecord) {
    setEvalTarget(sub);
    setEStatus(str(sub.status) === "Resubmission Required" ? "Resubmission Required" : "Evaluated");
    setEMarks(sub.marks !== null && sub.marks !== undefined ? String(sub.marks) : "");
    setEGrade(str(sub.grade, "A"));
    setEFeedback(str(sub.feedback, ""));
    setEPublish(Boolean(sub.published ?? true));
    setErr("");
  }

  async function handleEvaluate(e: React.FormEvent) {
    e.preventDefault();
    if (!evalTarget) return;
    const asn = asnById.get(str(evalTarget.assignment_id));
    const maxM = num(asn?.max_marks, 100);
    const parsedMarks = eStatus === "Evaluated" && eMarks !== "" ? Number(eMarks) : null;
    if (eStatus === "Evaluated") {
      if (parsedMarks === null || !Number.isFinite(parsedMarks) || parsedMarks < 0 || parsedMarks > maxM) {
        setErr(`Marks must be between 0 and ${maxM}.`);
        return;
      }
    }
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>("/api/faculty/assignments/evaluate", {
        method: "POST",
        body: JSON.stringify({
          submission_id: evalTarget.id,
          marks: parsedMarks,
          grade: eStatus === "Evaluated" ? eGrade : null,
          feedback: eFeedback.trim(),
          status: eStatus,
          published: ePublish,
          resubmission_deadline: eStatus === "Resubmission Required" ? eResubDate : null,
        }),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Evaluation failed."));
      } else {
        setEvalTarget(null);
        const msg = eStatus === "Resubmission Required"
          ? "Resubmission requested and student notified."
          : ePublish
          ? "Evaluation saved and published to student."
          : "Evaluation saved as draft (not yet visible to student).";
        setOk(msg);
        onUpdated(msg);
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
        title="Assignment Management"
        subtitle="Create and publish assignments, track submissions, evaluate work, and control result publication"
        action={
          <button type="button" className="btn btn-sm btn-primary" onClick={() => setCreateOpen(true)}>
            <Plus size={14} /> Create Assignment
          </button>
        }
      />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />

      <div className="kpi-grid">
        <KpiCard label="Published Assignments" value={assignments.length} sub="Across assigned subjects" icon={<FilePlus2 size={16} />} />
        <KpiCard label="Total Submissions" value={submissions.length} sub="Received from students" icon={<FileText size={16} />} />
        <KpiCard label="Pending Evaluation" value={pendingEvals} sub="Awaiting faculty review" icon={<ClipboardCheck size={16} />} tone={pendingEvals > 0 ? "danger" : "success"} />
        <KpiCard label="Evaluated" value={evaluatedCount} sub="Graded / feedback given" icon={<CheckCircle2 size={16} />} tone="success" />
      </div>

      <div className="row" style={{ gap: 8, flexWrap: "wrap", justifyContent: "space-between" }}>
        <div className="row" style={{ gap: 8 }}>
          <button type="button" className={`btn btn-sm ${tab === "assignments" ? "btn-primary" : "btn-outline"}`} onClick={() => setTab("assignments")}>
            Assignments ({assignments.length})
          </button>
          <button type="button" className={`btn btn-sm ${tab === "submissions" ? "btn-primary" : "btn-outline"}`} onClick={() => setTab("submissions")}>
            Submissions & Evaluation ({submissions.length})
          </button>
        </div>
        <div className="row" style={{ gap: 8 }}>
          <div className="cms-search-box" style={{ display: "flex", width: 220 }}>
            <Search size={14} />
            <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search title, student, code..." />
          </div>
          <select value={subjFilter} onChange={(e) => setSubjFilter(e.target.value)}>
            <option value="All">All Subjects</option>
            {subjects.map((s) => <option key={str(s.code)} value={str(s.code)}>{str(s.code)}</option>)}
          </select>
        </div>
      </div>

      {tab === "assignments" ? (
        <SectionCard title={`Assignments (${filteredAssignments.length})`} subtitle="Live records connected to Student & Parent dashboards">
          {filteredAssignments.length === 0 ? (
            <EmptyState title="No assignments found" description="Create an assignment for one of your assigned subjects." />
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr><th>Title</th><th>Subject</th><th>Type</th><th>Due Date</th><th>Max Marks</th><th>Submissions</th><th>Status</th></tr>
                </thead>
                <tbody>
                  {filteredAssignments.map((a) => {
                    const subCount = submissions.filter((s) => str(s.assignment_id) === str(a.id)).length;
                    return (
                      <tr key={str(a.id)}>
                        <td>
                          <strong>{str(a.title)}</strong>
                          <div className="text-muted" style={{ fontSize: 12 }}>Sec {str(a.section, "A")} · {a.allow_resubmission ? "Resubmission allowed" : "Single submission"}</div>
                        </td>
                        <td className="tabular">{str(a.subject_code)}</td>
                        <td><span className="pill info">{str(a.assignment_type, "Theory")}</span></td>
                        <td className="tabular">{str(a.due_date)}</td>
                        <td className="tabular">{str(a.max_marks)}</td>
                        <td className="tabular">{subCount}</td>
                        <td><StatusBadge value={a.status || "Active"} /></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </SectionCard>
      ) : (
        <SectionCard title={`Student Submissions (${filteredSubmissions.length})`} subtitle="Evaluations become visible to students only when Published">
          {filteredSubmissions.length === 0 ? (
            <EmptyState title="No submissions received" description="Student submissions for your assignments will appear here." />
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr><th>Student</th><th>Assignment</th><th>Version</th><th>Submitted</th><th>Marks</th><th>Visibility</th><th>Status</th><th>Action</th></tr>
                </thead>
                <tbody>
                  {filteredSubmissions.map((s) => {
                    const asn = asnById.get(str(s.assignment_id));
                    return (
                      <tr key={str(s.id)}>
                        <td className="tabular">
                          <strong>{str(s.student_name || s.roll_no || s.student_id)}</strong>
                          {s.roll_no ? <div className="text-muted" style={{ fontSize: 11.5 }}>{str(s.roll_no)}</div> : null}
                        </td>
                        <td>
                          <div>{str(asn?.title, str(s.assignment_id))}</div>
                          <div className="text-muted" style={{ fontSize: 12 }}>{str(asn?.subject_code)}</div>
                        </td>
                        <td className="tabular">v{str(s.version, "1")}</td>
                        <td className="tabular">{str(s.submitted_at).slice(0, 10)}</td>
                        <td className="tabular">{s.marks !== null && s.marks !== undefined ? `${s.marks} / ${str(asn?.max_marks, "—")}` : "—"}</td>
                        <td><StatusBadge value={s.published ? "Published" : "Draft"} /></td>
                        <td><StatusBadge value={s.status || "Submitted"} /></td>
                        <td>
                          <button type="button" className="btn btn-sm btn-primary" onClick={() => openEvaluate(s)}>
                            Evaluate
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </SectionCard>
      )}

      <Modal open={createOpen} title="Create & Publish Assignment" onClose={() => setCreateOpen(false)}>
        <form onSubmit={handleCreate} className="stack" style={{ gap: 12 }}>
          <div className="grid-2">
            <div className="field">
              <label htmlFor="asn-subj">Subject</label>
              <select id="asn-subj" value={cSubj} onChange={(e) => setCSubj(e.target.value)}>
                {subjects.map((s) => <option key={str(s.code)} value={str(s.code)}>{str(s.code)} — {str(s.name)}</option>)}
              </select>
            </div>
            <div className="field">
              <label htmlFor="asn-type">Assignment Type</label>
              <select id="asn-type" value={cType} onChange={(e) => setCType(e.target.value)}>
                <option>Theory Assignment</option>
                <option>Laboratory Assignment</option>
                <option>Project</option>
                <option>Case Study</option>
                <option>Presentation</option>
              </select>
            </div>
          </div>
          <div className="field">
            <label htmlFor="asn-title">Title</label>
            <input id="asn-title" value={cTitle} onChange={(e) => setCTitle(e.target.value)} placeholder="e.g., BCNF Normalization Case Study" required />
          </div>
          <div className="grid-3">
            <div className="field">
              <label htmlFor="asn-due">Due Date</label>
              <input id="asn-due" type="date" value={cDue} onChange={(e) => setCDue(e.target.value)} required />
            </div>
            <div className="field">
              <label htmlFor="asn-max">Max Marks</label>
              <input id="asn-max" type="number" min={1} value={cMax} onChange={(e) => setCMax(e.target.value)} required />
            </div>
            <div className="field">
              <label htmlFor="asn-sec">Section</label>
              <input id="asn-sec" value={cSection} onChange={(e) => setCSection(e.target.value)} />
            </div>
          </div>
          <div className="field">
            <label htmlFor="asn-inst">Instructions</label>
            <textarea id="asn-inst" rows={3} value={cInstructions} onChange={(e) => setCInstructions(e.target.value)} placeholder="Submission format, rubric notes, or references..." />
          </div>
          <div className="row" style={{ gap: 16 }}>
            <label className="row" style={{ gap: 6, fontSize: 13 }}>
              <input type="checkbox" checked={cAllowResub} onChange={(e) => setCAllowResub(e.target.checked)} /> Allow resubmission
            </label>
            <label className="row" style={{ gap: 6, fontSize: 13 }}>
              <input type="checkbox" checked={cAllowLate} onChange={(e) => setCAllowLate(e.target.checked)} /> Allow late submission
            </label>
          </div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setCreateOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Publishing..." : "Publish Assignment"}</button>
          </div>
        </form>
      </Modal>

      <Modal open={Boolean(evalTarget)} title={evalTarget ? `Evaluate Submission · ${str(evalTarget.id)}` : "Evaluate"} onClose={() => setEvalTarget(null)}>
        {evalTarget && (() => {
          const asn = asnById.get(str(evalTarget.assignment_id));
          const maxM = num(asn?.max_marks, 100);
          return (
            <form onSubmit={handleEvaluate} className="stack" style={{ gap: 12 }}>
              <div className="kv-grid" style={{ padding: 10, background: "var(--color-surface-subtle)", borderRadius: 8 }}>
                <div><div className="kv-key">Student</div><div className="kv-val">{str(evalTarget.student_id)}</div></div>
                <div><div className="kv-key">Assignment</div><div className="kv-val">{str(asn?.title)}</div></div>
                <div><div className="kv-key">Answer / Notes</div><div className="kv-val">{str(evalTarget.answer_text || evalTarget.notes)}</div></div>
                <div><div className="kv-key">Max Marks</div><div className="kv-val tabular">{maxM}</div></div>
              </div>
              <div className="grid-2">
                <div className="field">
                  <label htmlFor="ev-status">Evaluation Decision</label>
                  <select id="ev-status" value={eStatus} onChange={(e) => setEStatus(e.target.value as typeof eStatus)}>
                    <option value="Evaluated">Evaluated</option>
                    <option value="Resubmission Required">Resubmission Required</option>
                  </select>
                </div>
                {eStatus === "Evaluated" ? (
                  <div className="field">
                    <label htmlFor="ev-marks">Marks (0 – {maxM})</label>
                    <input id="ev-marks" type="number" step="0.5" min={0} max={maxM} value={eMarks} onChange={(e) => setEMarks(e.target.value)} required />
                  </div>
                ) : (
                  <div className="field">
                    <label htmlFor="ev-resub">Resubmission Deadline</label>
                    <input id="ev-resub" type="date" value={eResubDate} onChange={(e) => setEResubDate(e.target.value)} required />
                  </div>
                )}
              </div>
              {eStatus === "Evaluated" && (
                <div className="field">
                  <label htmlFor="ev-grade">Grade</label>
                  <select id="ev-grade" value={eGrade} onChange={(e) => setEGrade(e.target.value)}>
                    {["O", "A+", "A", "B+", "B", "C", "F"].map((g) => <option key={g} value={g}>{g}</option>)}
                  </select>
                </div>
              )}
              <div className="field">
                <label htmlFor="ev-fb">Feedback Remarks</label>
                <textarea id="ev-fb" rows={3} value={eFeedback} onChange={(e) => setEFeedback(e.target.value)} placeholder="Constructive evaluation feedback..." />
              </div>
              <label className="row" style={{ gap: 6, fontSize: 13 }}>
                <input type="checkbox" checked={ePublish} onChange={(e) => setEPublish(e.target.checked)} />
                Publish marks & feedback to student immediately (uncheck to save as draft)
              </label>
              <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
                <button type="button" className="btn" onClick={() => setEvalTarget(null)}>Cancel</button>
                <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving..." : "Save Evaluation"}</button>
              </div>
            </form>
          );
        })()}
      </Modal>
    </div>
  );
}

/* ─── 9. Study Materials (LIVE API) ─────────────────────────────────────── */
interface MaterialItem {
  id: string;
  subject_code: string;
  unit: string;
  title: string;
  category: string;
  file_name: string;
  status: "Draft" | "Published" | "Archived";
}

export function FacultyStudyMaterialsView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const subjects = asArray(data.subjects);
  const [items, setItems] = useState<MaterialItem[]>(
    () => (Array.isArray(data.materials) ? (data.materials as MaterialItem[]) : [])
  );
  const [open, setOpen] = useState(false);
  const [preview, setPreview] = useState<MaterialItem | null>(null);
  const [mSubj, setMSubj] = useState(str(subjects[0]?.code, "CS501"));
  const [mUnit, setMUnit] = useState("Unit I");
  const [mTitle, setMTitle] = useState("");
  const [mCat, setMCat] = useState("Lecture Notes (PDF)");
  const [mFile, setMFile] = useState<File | null>(null);
  const [mStatus, setMStatus] = useState<"Draft" | "Published">("Draft");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let cancelled = false;
    boltFetch<FacultyRecord>("/api/faculty/materials")
      .then((res) => {
        if (cancelled || !res || res.ok === false || !Array.isArray(res.materials)) return;
        setItems(res.materials as MaterialItem[]);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleAdd(e: React.FormEvent) {
    e.preventDefault();
    if (!mTitle.trim()) {
      setErr("Material title is required.");
      return;
    }
    if (mFile && mFile.size > 15 * 1024 * 1024) {
      setErr("File exceeds 15 MB limit.");
      return;
    }
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>("/api/faculty/materials", {
        method: "POST",
        body: JSON.stringify({
          subject_code: mSubj,
          unit: mUnit,
          title: mTitle.trim(),
          category: mCat,
          file_name: mFile?.name || "LectureNotes.pdf",
          status: mStatus,
        }),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Failed to upload study material."));
      } else {
        if (res.material) {
          setItems((prev) => [res.material as MaterialItem, ...prev]);
        }
        setOpen(false);
        setMTitle("");
        setMFile(null);
        setNotice("Study material uploaded.");
        onUpdated("Study material uploaded.");
      }
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Network error");
    } finally {
      setBusy(false);
    }
  }

  async function publishMaterial(id: string) {
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>(`/api/faculty/materials/${encodeURIComponent(id)}`, {
        method: "PATCH",
        body: JSON.stringify({ status: "Published" }),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Failed to publish material."));
      } else {
        setItems((p) => p.map((x) => (x.id === id ? { ...x, status: "Published" } : x)));
        setNotice("Study material published.");
        onUpdated("Study material published.");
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
        title="Study Materials"
        subtitle="Upload lecture notes, slides, lab manuals, and links mapped to subjects and syllabus units"
        action={
          <button type="button" className="btn btn-sm btn-primary" onClick={() => setOpen(true)}>
            <Upload size={13} /> Upload Material
          </button>
        }
      />
      <InlineFeedback error={err} success={notice} onClearError={() => setErr("")} onClearSuccess={() => setNotice("")} />

      <SectionCard title={`Material Repository (${items.length})`} subtitle="Students see only Published resources mapped to their enrolled subjects">
        {items.length === 0 ? (
          <EmptyState
            title="No study materials uploaded yet"
            description="Upload PDF, PPT, DOCX, or reference resources to share them with students enrolled in this subject."
            action={<button type="button" className="btn btn-sm btn-primary" onClick={() => setOpen(true)}>Upload Study Material</button>}
          />
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Title</th><th>Subject / Unit</th><th>Category</th><th>File</th><th>Status</th><th>Action</th></tr></thead>
              <tbody>
                {items.map((it) => (
                  <tr key={it.id}>
                    <td><strong>{it.title}</strong></td>
                    <td>{it.subject_code} · {it.unit}</td>
                    <td><span className="pill info">{it.category}</span></td>
                    <td>{it.file_name}</td>
                    <td><StatusBadge value={it.status} /></td>
                    <td className="row" style={{ gap: 6 }}>
                      <button type="button" className="btn btn-sm" onClick={() => setPreview(it)}><Eye size={12} /> View</button>
                      {it.status === "Draft" && (
                        <button type="button" className="btn btn-sm btn-primary" disabled={busy} onClick={() => publishMaterial(it.id)}>
                          Publish
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <Modal open={open} title="Upload Study Material" onClose={() => setOpen(false)}>
        <form onSubmit={handleAdd} className="stack" style={{ gap: 12 }}>
          <div className="grid-2">
            <div className="field">
              <label htmlFor="mat-subj">Subject</label>
              <select id="mat-subj" value={mSubj} onChange={(e) => setMSubj(e.target.value)}>
                {subjects.map((s) => <option key={str(s.code)} value={str(s.code)}>{str(s.code)}</option>)}
              </select>
            </div>
            <div className="field">
              <label htmlFor="mat-unit">Unit</label>
              <select id="mat-unit" value={mUnit} onChange={(e) => setMUnit(e.target.value)}>
                {["Unit I", "Unit II", "Unit III", "Unit IV", "Unit V"].map((u) => <option key={u}>{u}</option>)}
              </select>
            </div>
          </div>
          <div className="field">
            <label htmlFor="mat-title">Resource Title</label>
            <input id="mat-title" value={mTitle} onChange={(e) => setMTitle(e.target.value)} required placeholder="e.g., Unit II Indexing & B+ Trees Slides" />
          </div>
          <div className="grid-2">
            <div className="field">
              <label htmlFor="mat-cat">Category</label>
              <select id="mat-cat" value={mCat} onChange={(e) => setMCat(e.target.value)}>
                <option>Lecture Notes (PDF)</option>
                <option>Presentation (PPT/PPTX)</option>
                <option>Document (DOCX)</option>
                <option>Lab Manual</option>
                <option>Reference Link</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="mat-status">Visibility</label>
              <select id="mat-status" value={mStatus} onChange={(e) => setMStatus(e.target.value as "Draft" | "Published")}>
                <option value="Draft">Save as Draft</option>
                <option value="Published">Published</option>
              </select>
            </div>
          </div>
          <div className="field">
            <label htmlFor="mat-file">Attachment (PDF, PPT, PPTX, DOCX · max 15 MB)</label>
            <input id="mat-file" type="file" accept=".pdf,.ppt,.pptx,.doc,.docx" onChange={(e) => setMFile(e.target.files?.[0] || null)} />
          </div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving..." : "Save Material"}</button>
          </div>
        </form>
      </Modal>

      <Modal open={Boolean(preview)} title={preview?.title || "Material Details"} onClose={() => setPreview(null)}>
        {preview && (
          <div className="kv-grid">
            <div><div className="kv-key">Subject & Unit</div><div className="kv-val">{preview.subject_code} · {preview.unit}</div></div>
            <div><div className="kv-key">Category</div><div className="kv-val">{preview.category}</div></div>
            <div><div className="kv-key">File</div><div className="kv-val">{preview.file_name}</div></div>
            <div><div className="kv-key">Status</div><div className="kv-val"><StatusBadge value={preview.status} /></div></div>
          </div>
        )}
      </Modal>
    </div>
  );
}

/* ─── 10. Lesson Plans (LIVE API) ───────────────────────────────────────── */
interface LessonItem {
  id: string;
  subject_code: string;
  unit: string;
  topic: string;
  methodology: string;
  planned_date: string;
  status: "Planned" | "In Progress" | "Completed";
  hod_status: "Pending" | "Approved";
}

export function FacultyLessonPlansView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const subjects = asArray(data.subjects);
  const [plans, setPlans] = useState<LessonItem[]>(
    () => (Array.isArray(data.lesson_plans) ? (data.lesson_plans as LessonItem[]) : [])
  );
  const [open, setOpen] = useState(false);
  const [pSubj, setPSubj] = useState(str(subjects[0]?.code, "CS501"));
  const [pUnit, setPUnit] = useState("Unit I");
  const [pTopic, setPTopic] = useState("");
  const [pMeth, setPMeth] = useState("Interactive Lecture");
  const [pDate, setPDate] = useState("2027-01-05");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let cancelled = false;
    boltFetch<FacultyRecord>("/api/faculty/lesson-plans")
      .then((res) => {
        if (cancelled || !res || res.ok === false || !Array.isArray(res.lesson_plans)) return;
        setPlans(res.lesson_plans as LessonItem[]);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    if (!pTopic.trim()) return;
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>("/api/faculty/lesson-plans", {
        method: "POST",
        body: JSON.stringify({
          subject_code: pSubj,
          unit: pUnit,
          topic: pTopic.trim(),
          methodology: pMeth,
          planned_date: pDate,
          status: "Planned",
        }),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Failed to save lesson plan."));
      } else {
        if (res.lesson_plan) {
          setPlans((prev) => [res.lesson_plan as LessonItem, ...prev]);
        }
        setOpen(false);
        setPTopic("");
        setNotice("Lesson plan saved.");
        onUpdated("Lesson plan saved.");
      }
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Network error");
    } finally {
      setBusy(false);
    }
  }

  async function handleStatusChange(id: string, nextStatus: LessonItem["status"]) {
    setPlans((prev) => prev.map((x) => (x.id === id ? { ...x, status: nextStatus } : x)));
    try {
      const res = await boltFetch<FacultyRecord>(`/api/faculty/lesson-plans/${encodeURIComponent(id)}`, {
        method: "PATCH",
        body: JSON.stringify({ status: nextStatus }),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Failed to update lesson plan status."));
      } else {
        setNotice(`Lesson plan marked ${nextStatus}.`);
        onUpdated(`Lesson plan marked ${nextStatus}.`);
      }
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Network error");
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Lesson Plans"
        subtitle="Plan topics, teaching methodology, planned vs actual dates, and HOD review status"
        action={<button type="button" className="btn btn-sm btn-primary" onClick={() => setOpen(true)}><Plus size={13} /> New Lesson Plan</button>}
      />
      <InlineFeedback error={err} success={notice} onClearError={() => setErr("")} onClearSuccess={() => setNotice("")} />

      <SectionCard title={`Lesson Plans (${plans.length})`} subtitle="Monitored by HOD & Academic Admin">
        {plans.length === 0 ? (
          <EmptyState title="No lesson plans created" description="Use New Lesson Plan to draft and save a unit-wise teaching schedule." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Subject / Unit</th><th>Topic</th><th>Methodology</th><th>Planned Date</th><th>Progress</th><th>HOD Review</th></tr></thead>
              <tbody>
                {plans.map((p) => (
                  <tr key={p.id}>
                    <td><strong>{p.subject_code}</strong> · {p.unit}</td>
                    <td>{p.topic}</td>
                    <td>{p.methodology}</td>
                    <td className="tabular">{p.planned_date}</td>
                    <td>
                      <select value={p.status} onChange={(e) => handleStatusChange(p.id, e.target.value as LessonItem["status"])}>
                        <option>Planned</option><option>In Progress</option><option>Completed</option>
                      </select>
                    </td>
                    <td><StatusBadge value={p.hod_status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <Modal open={open} title="Create Lesson Plan" onClose={() => setOpen(false)}>
        <form onSubmit={handleSave} className="stack" style={{ gap: 12 }}>
          <div className="grid-2">
            <div className="field">
              <label htmlFor="lp-subj">Subject</label>
              <select id="lp-subj" value={pSubj} onChange={(e) => setPSubj(e.target.value)}>
                {subjects.map((s) => <option key={str(s.code)} value={str(s.code)}>{str(s.code)}</option>)}
              </select>
            </div>
            <div className="field">
              <label htmlFor="lp-unit">Unit</label>
              <select id="lp-unit" value={pUnit} onChange={(e) => setPUnit(e.target.value)}>
                {["Unit I", "Unit II", "Unit III", "Unit IV", "Unit V"].map((u) => <option key={u}>{u}</option>)}
              </select>
            </div>
          </div>
          <div className="field">
            <label htmlFor="lp-topic">Topic & Learning Outcome</label>
            <input id="lp-topic" value={pTopic} onChange={(e) => setPTopic(e.target.value)} required placeholder="e.g., ACID Transactions & Two-Phase Locking" />
          </div>
          <div className="grid-2">
            <div className="field">
              <label htmlFor="lp-meth">Teaching Methodology</label>
              <select id="lp-meth" value={pMeth} onChange={(e) => setPMeth(e.target.value)}>
                <option>Interactive Lecture</option><option>Lab Demonstration</option><option>Case Discussion</option><option>Flipped Classroom</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="lp-date">Planned Date</label>
              <input id="lp-date" type="date" value={pDate} onChange={(e) => setPDate(e.target.value)} required />
            </div>
          </div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving..." : "Save Lesson Plan"}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

/* ─── 11. Course Progress (LIVE API) ────────────────────────────────────── */
interface UnitProgress {
  unit: string;
  pct: number;
  status: string;
}

export function FacultyCourseProgressView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const subjects = asArray(data.subjects);
  const attendance = asArray(data.attendance);
  const [selected, setSelected] = useState(str(subjects[0]?.code, ""));
  const [progressMap, setProgressMap] = useState<Record<string, { conducted: number; planned: number; overall_pct: number; units: UnitProgress[] }>>({});
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");
  const subj = subjects.find((s) => str(s.code) === selected) || subjects[0];
  const subjCode = str(subj?.code, "");

  useEffect(() => {
    let cancelled = false;
    boltFetch<FacultyRecord>("/api/faculty/course-progress")
      .then((res) => {
        if (cancelled || !res || res.ok === false || !res.progress) return;
        setProgressMap(res.progress as Record<string, { conducted: number; planned: number; overall_pct: number; units: UnitProgress[] }>);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  const liveSubjProg = progressMap[subjCode];
  const avgConducted = useMemo(() => {
    if (liveSubjProg) return liveSubjProg.conducted;
    if (!subj) return 0;
    const rows = attendance.filter((a) => str(a.subject_code) === str(subj.code));
    if (!rows.length) return 0;
    return Math.max(...rows.map((r) => num(r.conducted)));
  }, [liveSubjProg, subj, attendance]);

  const plannedTotal = liveSubjProg?.planned || 45;
  const unitRows: UnitProgress[] = liveSubjProg?.units?.length
    ? liveSubjProg.units
    : ["Unit I", "Unit II", "Unit III", "Unit IV", "Unit V"].map((u, idx) => {
        const p = Math.max(0, Math.min(100, Math.round(((avgConducted - idx * 9) / 9) * 100)));
        return { unit: u, pct: p, status: p >= 100 ? "Completed" : p > 0 ? "In Progress" : "Pending" };
      });
  const approxPct = liveSubjProg?.overall_pct ?? Math.min(100, Math.round((avgConducted / plannedTotal) * 100));

  async function updateUnit(unit: string, pct: number) {
    if (!subjCode) return;
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>(`/api/faculty/course-progress/${encodeURIComponent(subjCode)}`, {
        method: "PATCH",
        body: JSON.stringify({ unit, pct }),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Failed to update course progress."));
      } else {
        setProgressMap((prev) => {
          const curr = prev[subjCode] || { conducted: avgConducted, planned: plannedTotal, overall_pct: approxPct, units: unitRows };
          const nextUnits = curr.units.map((u) =>
            u.unit === unit ? { unit, pct, status: pct >= 100 ? "Completed" : pct > 0 ? "In Progress" : "Pending" } : u
          );
          const overall = Math.round(nextUnits.reduce((s, u) => s + u.pct, 0) / nextUnits.length);
          return { ...prev, [subjCode]: { ...curr, units: nextUnits, overall_pct: overall } };
        });
        setNotice(`${subjCode} ${unit} updated to ${pct}%.`);
        onUpdated(`${subjCode} ${unit} progress saved.`);
      }
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Network error");
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Course Progress"
        subtitle="Syllabus completion vs classes conducted (shared for HOD & Academic Admin monitoring)"
      />
      <InlineFeedback error={err} success={notice} onClearError={() => setErr("")} onClearSuccess={() => setNotice("")} />
      <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
        {subjects.map((s) => (
          <button
            key={str(s.code)}
            type="button"
            className={`btn btn-sm ${str(subj?.code) === str(s.code) ? "btn-primary" : "btn-outline"}`}
            onClick={() => setSelected(str(s.code))}
          >
            {str(s.code)} — {str(s.name)}
          </button>
        ))}
      </div>
      {subj && (
        <div className="grid-2" style={{ alignItems: "start" }}>
          <SectionCard title="Delivery Progress Overview" subtitle={`${str(subj.code)} · ${str(subj.name)}`}>
            <DonutChart
              percent={approxPct}
              color="var(--color-accent)"
              label="Overall Syllabus Completion"
              sub={`${avgConducted} of ${plannedTotal} planned lecture hours conducted`}
            />
          </SectionCard>
          <SectionCard title="Unit-wise Status" subtitle="Update unit syllabus completion percentage">
            <div className="stack" style={{ gap: 12 }}>
              {unitRows.map((u) => (
                <div key={u.unit} className="stack" style={{ gap: 6 }}>
                  <ProgressBarRow
                    label={u.unit}
                    valueLabel={u.pct >= 100 ? "Completed" : u.pct > 0 ? `${u.pct}% In Progress` : "Pending"}
                    percent={u.pct}
                    color={u.pct >= 100 ? "var(--color-success)" : u.pct > 0 ? "var(--color-primary)" : "#94A3B8"}
                  />
                  <div className="row" style={{ gap: 6, justifyContent: "flex-end" }}>
                    {[0, 50, 100].map((v) => (
                      <button
                        key={v}
                        type="button"
                        className={`btn btn-sm ${u.pct === v ? "btn-primary" : "btn-outline"}`}
                        onClick={() => updateUnit(u.unit, v)}
                      >
                        {v === 100 ? "Complete" : `${v}%`}
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </SectionCard>
        </div>
      )}
    </div>
  );
}

/* ─── 12. Internal Assessment (LIVE API) ────────────────────────────────── */
export function FacultyInternalAssessmentView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const subjects = asArray(data.subjects);
  const students = asArray(data.students);
  const existingMarks = asArray(data.internal_marks);

  const [subjectCode, setSubjectCode] = useState(str(subjects[0]?.code, "CS501"));
  const [exam, setExam] = useState("Mid Examination 1");
  const [maxMarks, setMaxMarks] = useState("30");
  const [publish, setPublish] = useState(false);
  const [scores, setScores] = useState<Record<string, string>>({});
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  const maxM = Math.max(1, num(maxMarks, 30));

  async function saveAll() {
    const entries = students.filter((st) => {
      const v = scores[str(st.id)];
      return v !== undefined && v !== "";
    });
    if (entries.length === 0) {
      setErr("Enter marks for at least one student before saving.");
      setConfirmOpen(false);
      return;
    }
    for (const st of entries) {
      const val = Number(scores[str(st.id)]);
      if (!Number.isFinite(val) || val < 0 || val > maxM) {
        setErr(`Invalid marks for ${str(st.name)}: must be between 0 and ${maxM}.`);
        setConfirmOpen(false);
        return;
      }
    }
    setBusy(true);
    setErr("");
    try {
      let saved = 0;
      for (const st of entries) {
        const res = await boltFetch<FacultyRecord>("/api/faculty/marks", {
          method: "POST",
          body: JSON.stringify({
            student_id: str(st.id),
            subject_code: subjectCode,
            exam,
            marks: Math.round(Number(scores[str(st.id)])),
            max_marks: maxM,
            published: publish,
            component_type: "Mid Examination",
          }),
        });
        if (res.ok === false || res.error) {
          throw new Error(str(res.error, `Failed for ${str(st.name)}`));
        }
        saved += 1;
      }
      setConfirmOpen(false);
      const msg = `${saved} mark entry(ies) saved (${publish ? "Published to Students/Exam Cell" : "Saved as Draft"}).`;
      setOk(msg);
      onUpdated(msg);
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Marks save failed.");
      setConfirmOpen(false);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Internal Assessment"
        subtitle="Student-wise internal marks entry, validation, draft vs published state (feeds Examination workflow)"
      />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />

      <SectionCard
        title="Marks Entry Sheet"
        subtitle="Only authorized faculty can enter internal marks; final semester result publication remains with Examination Controller"
        action={
          <button type="button" className="btn btn-sm btn-primary" disabled={busy} onClick={() => setConfirmOpen(true)}>
            <Send size={13} /> {publish ? "Submit & Publish" : "Save Draft Marks"}
          </button>
        }
      >
        <div className="grid-3" style={{ marginBottom: 14 }}>
          <div className="field">
            <label htmlFor="ia-subj">Subject</label>
            <select id="ia-subj" value={subjectCode} onChange={(e) => setSubjectCode(e.target.value)}>
              {subjects.map((s) => <option key={str(s.code)} value={str(s.code)}>{str(s.code)} — {str(s.name)}</option>)}
            </select>
          </div>
          <div className="field">
            <label htmlFor="ia-exam">Assessment</label>
            <select id="ia-exam" value={exam} onChange={(e) => setExam(e.target.value)}>
              <option>Mid Examination 1</option>
              <option>Mid Examination 2</option>
              <option>Quiz / Seminar</option>
              <option>Internal Total</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="ia-max">Maximum Marks</label>
            <input id="ia-max" type="number" min={1} max={100} value={maxMarks} onChange={(e) => setMaxMarks(e.target.value)} />
          </div>
        </div>

        <label className="row" style={{ gap: 6, fontSize: 13, marginBottom: 12 }}>
          <input type="checkbox" checked={publish} onChange={(e) => setPublish(e.target.checked)} />
          Publish immediately to Student, Parent & HOD views
        </label>

        {students.length === 0 ? (
          <EmptyState title="No students in assigned class" description="Students mapped to your department will appear here." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Roll No.</th><th>Student Name</th><th>Existing Record</th><th>Marks (0–{maxM})</th><th>Status</th></tr></thead>
              <tbody>
                {students.map((st) => {
                  const sid = str(st.id);
                  const existing = existingMarks.find((m) => str(m.student_id) === sid && str(m.subject_code) === subjectCode && str(m.exam) === exam);
                  return (
                    <tr key={sid}>
                      <td className="tabular"><strong>{str(st.roll_no || sid)}</strong></td>
                      <td>{str(st.name)}</td>
                      <td className="tabular">{existing ? `${num(existing.marks)} / ${num(existing.max_marks, maxM)}` : "—"}</td>
                      <td style={{ width: 150 }}>
                        <input
                          type="number"
                          min={0}
                          max={maxM}
                          placeholder={existing ? String(existing.marks) : `0–${maxM}`}
                          value={scores[sid] ?? ""}
                          onChange={(e) => setScores((p) => ({ ...p, [sid]: e.target.value }))}
                        />
                      </td>
                      <td>{existing ? <StatusBadge value={existing.published ? "Published" : "Draft"} /> : <StatusBadge value="Pending" />}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <ConfirmDialog
        open={confirmOpen}
        title={publish ? "Publish Internal Marks?" : "Save Draft Marks?"}
        message={publish
          ? `Marks entered for ${subjectCode} (${exam}) will be published and visible to students, parents, and HOD.`
          : `Marks entered for ${subjectCode} (${exam}) will be saved as Draft (not visible to students yet).`}
        confirmLabel={publish ? "Publish Marks" : "Save Draft"}
        busy={busy}
        onCancel={() => setConfirmOpen(false)}
        onConfirm={saveAll}
      />
    </div>
  );
}

/* ─── 13. Practical and Lab Marks (LIVE API) ────────────────────────────── */
export function FacultyLabMarksView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const subjects = asArray(data.subjects);
  const labSubjects = subjects.filter((s) => str(s.type).toLowerCase().includes("lab") || str(s.type).toLowerCase().includes("pract"));
  const options = labSubjects.length ? labSubjects : subjects;
  const students = asArray(data.students);

  const [subjectCode, setSubjectCode] = useState(str(options[0]?.code, "CS504"));
  const [rows, setRows] = useState<Record<string, { exp: string; record: string; viva: string }>>({});
  const [publish, setPublish] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  async function saveLabMarks() {
    const active = students.filter((st) => rows[str(st.id)]);
    if (!active.length) {
      setErr("Enter Experiment, Record, or Viva marks for at least one student.");
      return;
    }
    setBusy(true);
    setErr("");
    try {
      for (const st of active) {
        const sid = str(st.id);
        const r = rows[sid];
        const total = Math.min(50, Math.max(0, num(r.exp) + num(r.record) + num(r.viva)));
        const res = await boltFetch<FacultyRecord>("/api/faculty/marks", {
          method: "POST",
          body: JSON.stringify({
            student_id: sid,
            subject_code: subjectCode,
            exam: "Practical Lab Assessment",
            marks: Math.round(total),
            max_marks: 50,
            published: publish,
            component_type: "Practical / Lab",
          }),
        });
        if (res.ok === false || res.error) throw new Error(str(res.error, "Failed to save lab marks"));
      }
      const msg = `Practical marks saved for ${active.length} student(s) in ${subjectCode}.`;
      setOk(msg);
      onUpdated(msg);
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Error saving practical marks");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Practical and Lab Marks"
        subtitle="Experiment, record book, and viva evaluation (total /50 saved via POST /api/faculty/marks)"
        action={
          <button type="button" className="btn btn-sm btn-primary" disabled={busy} onClick={saveLabMarks}>
            <FlaskConical size={13} /> {busy ? "Saving..." : "Save Practical Marks"}
          </button>
        }
      />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />

      <SectionCard title="Laboratory Assessment Sheet" subtitle="Experiment (20) + Record (15) + Viva (15) = Total (50)">
        <div className="row" style={{ gap: 12, marginBottom: 14, flexWrap: "wrap" }}>
          <div className="field" style={{ minWidth: 260 }}>
            <label htmlFor="lab-subj">Laboratory / Practical Subject</label>
            <select id="lab-subj" value={subjectCode} onChange={(e) => setSubjectCode(e.target.value)}>
              {options.map((s) => <option key={str(s.code)} value={str(s.code)}>{str(s.code)} — {str(s.name)}</option>)}
            </select>
          </div>
          <label className="row" style={{ gap: 6, fontSize: 13, marginTop: 18 }}>
            <input type="checkbox" checked={publish} onChange={(e) => setPublish(e.target.checked)} /> Publish to students
          </label>
        </div>

        <div className="table-wrap">
          <table>
            <thead><tr><th>Roll No.</th><th>Student</th><th>Experiment (20)</th><th>Record (15)</th><th>Viva (15)</th><th>Total (50)</th></tr></thead>
            <tbody>
              {students.map((st) => {
                const sid = str(st.id);
                const r = rows[sid] || { exp: "", record: "", viva: "" };
                const total = num(r.exp) + num(r.record) + num(r.viva);
                return (
                  <tr key={sid}>
                    <td className="tabular"><strong>{str(st.roll_no || sid)}</strong></td>
                    <td>{str(st.name)}</td>
                    <td style={{ width: 120 }}><input type="number" min={0} max={20} placeholder="0–20" value={r.exp} onChange={(e) => setRows((p) => ({ ...p, [sid]: { ...r, exp: e.target.value } }))} /></td>
                    <td style={{ width: 120 }}><input type="number" min={0} max={15} placeholder="0–15" value={r.record} onChange={(e) => setRows((p) => ({ ...p, [sid]: { ...r, record: e.target.value } }))} /></td>
                    <td style={{ width: 120 }}><input type="number" min={0} max={15} placeholder="0–15" value={r.viva} onChange={(e) => setRows((p) => ({ ...p, [sid]: { ...r, viva: e.target.value } }))} /></td>
                    <td className="tabular"><strong>{r.exp || r.record || r.viva ? `${total} / 50` : "—"}</strong></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </SectionCard>
    </div>
  );
}
