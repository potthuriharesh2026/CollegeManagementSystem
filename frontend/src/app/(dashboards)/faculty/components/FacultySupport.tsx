"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  ClipboardList,
  Eye,
  Lock,
  MessageSquare,
  Plus,
  Send,
  ShieldAlert,
} from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { KpiCard, Modal, SectionCard, StatusBadge } from "@/components/ui/Primitives";
import {
  asArray,
  EmptyState,
  FacultyRecord,
  InlineFeedback,
  num,
  PageHeader,
  str,
} from "./FacultyShared";

/* ─── 14. Examination Duties ────────────────────────────────────────────── */
export function FacultyExamDutiesView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const duties = asArray(data.invigilation_duties);
  const exams = asArray(data.exams);
  const [acked, setAcked] = useState<string[]>([]);
  const [conflictTarget, setConflictTarget] = useState<FacultyRecord | null>(null);
  const [conflictReason, setConflictReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");

  async function handleAcknowledge(id: string) {
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>(`/api/faculty/exam-duties/${encodeURIComponent(id)}/acknowledge`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Failed to acknowledge exam duty."));
      } else {
        setAcked((p) => [...p, id]);
        setNotice(`Duty ${id} acknowledged.`);
        onUpdated(`Exam duty ${id} acknowledged.`);
      }
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Network error");
    } finally {
      setBusy(false);
    }
  }

  async function handleConflict(e: React.FormEvent) {
    e.preventDefault();
    if (!conflictTarget || !conflictReason.trim()) return;
    const id = str(conflictTarget.id);
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>(`/api/faculty/exam-duties/${encodeURIComponent(id)}/conflict`, {
        method: "POST",
        body: JSON.stringify({ reason: conflictReason.trim() }),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Failed to report conflict."));
      } else {
        setConflictTarget(null);
        setNotice("Conflict reported to Examination Controller.");
        onUpdated("Exam duty conflict submitted.");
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
        title="Examination Duties"
        subtitle="Official invigilation schedules & examination assignments issued by Examination Controller"
      />
      <InlineFeedback error={err} success={notice} onClearError={() => setErr("")} onClearSuccess={() => setNotice("")} />

      <SectionCard title={`Assigned Invigilation Duties (${duties.length})`} subtitle="Acknowledge assigned duties or report scheduling conflicts">
        {duties.length === 0 ? (
          <EmptyState title="No invigilation duties assigned" description="Examination Controller duty assignments will appear here once published." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Exam / Subject</th><th>Date & Session</th><th>Room</th><th>Duty Type</th><th>Status</th><th>Action</th></tr></thead>
              <tbody>
                {duties.map((d) => {
                  const id = str(d.id);
                  const isAck = acked.includes(id) || str(d.status).toLowerCase() === "acknowledged";
                  return (
                    <tr key={id}>
                      <td><strong>{str(d.exam || d.subject_code || id)}</strong></td>
                      <td className="tabular">{str(d.date)} · {str(d.session)}</td>
                      <td>{str(d.room)}</td>
                      <td>{str(d.role || d.duty_type, "Invigilator")}</td>
                      <td><StatusBadge value={isAck ? "Acknowledged" : str(d.status, "Assigned")} /></td>
                      <td className="row" style={{ gap: 6 }}>
                        {!isAck && (
                          <button type="button" className="btn btn-sm btn-primary" disabled={busy} onClick={() => handleAcknowledge(id)}>
                            Acknowledge
                          </button>
                        )}
                        <button type="button" className="btn btn-sm" onClick={() => { setConflictTarget(d); setConflictReason(""); }}>
                          Conflict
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

      <SectionCard title={`Upcoming Institutional Examinations (${exams.length})`} subtitle="Read-only calendar reference">
        {exams.length === 0 ? (
          <EmptyState title="No examinations scheduled" description="No upcoming exam records returned." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Exam</th><th>Subject</th><th>Date</th><th>Room</th></tr></thead>
              <tbody>
                {exams.map((ex, i) => (
                  <tr key={str(ex.id, String(i))}>
                    <td><strong>{str(ex.name || ex.title || ex.id)}</strong></td>
                    <td>{str(ex.subject_code)}</td>
                    <td className="tabular">{str(ex.date)}</td>
                    <td>{str(ex.room)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <Modal open={Boolean(conflictTarget)} title="Report Duty Conflict" onClose={() => setConflictTarget(null)}>
        <form onSubmit={handleConflict} className="stack" style={{ gap: 12 }}>
          <div className="field">
            <label htmlFor="conf-reason">Reason for Conflict / Replacement Request</label>
            <textarea id="conf-reason" rows={3} value={conflictReason} onChange={(e) => setConflictReason(e.target.value)} required placeholder="Describe timetable clash, medical leave, or official duty conflict..." />
          </div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setConflictTarget(null)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Submitting..." : "Submit Conflict"}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

/* ─── 15. Student Mentoring ─────────────────────────────────────────────── */
export function FacultyMentoringView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const students = asArray(data.students);
  const attendance = asArray(data.attendance);
  const [notes, setNotes] = useState<{ id?: string; student: string; date: string; category: string; note: string; followUp: string }[]>([]);
  const [target, setTarget] = useState<FacultyRecord | null>(null);
  const [mDate, setMDate] = useState("2027-01-06");
  const [mCat, setMCat] = useState("Academic Progress");
  const [mNote, setMNote] = useState("");
  const [mFollow, setMFollow] = useState("2027-01-20");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let cancelled = false;
    boltFetch<FacultyRecord>("/api/faculty/mentoring")
      .then((res) => {
        if (cancelled || !res || res.ok === false || !Array.isArray(res.notes)) return;
        setNotes(res.notes as { id?: string; student: string; date: string; category: string; note: string; followUp: string }[]);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSaveNote(e: React.FormEvent) {
    e.preventDefault();
    if (!target || !mNote.trim()) return;
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>("/api/faculty/mentoring/notes", {
        method: "POST",
        body: JSON.stringify({
          student_id: str(target.id),
          date: mDate,
          category: mCat,
          note: mNote.trim(),
          follow_up: mFollow,
        }),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Failed to save mentoring note."));
      } else {
        const saved = (res.note || {
          student: str(target.name),
          date: mDate,
          category: mCat,
          note: mNote.trim(),
          followUp: mFollow,
        }) as { id?: string; student: string; date: string; category: string; note: string; followUp: string };
        setNotes((p) => [saved, ...p]);
        setTarget(null);
        setNotice("Confidential mentoring note saved.");
        onUpdated("Confidential mentoring note saved.");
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
        title="Student Mentoring"
        subtitle="Mentee follow-ups, academic concerns, and confidential mentoring notes"
        action={<span className="pill info" style={{ display: "inline-flex", alignItems: "center", gap: 4 }}><Lock size={11} /> Restricted Visibility</span>}
      />
      <InlineFeedback error={err} success={notice} onClearError={() => setErr("")} onClearSuccess={() => setNotice("")} />

      <SectionCard title={`Assigned Mentees (${students.length})`} subtitle="Students with attendance below 75% are highlighted for proactive follow-up">
        <div className="table-wrap">
          <table>
            <thead><tr><th>Roll No.</th><th>Student</th><th>Avg Attendance</th><th>Concern Flag</th><th>Action</th></tr></thead>
            <tbody>
              {students.map((st) => {
                const sid = str(st.id);
                const rows = attendance.filter((a) => str(a.student_id) === sid);
                const avg = rows.length ? Math.round(rows.reduce((s, r) => s + num(r.percentage), 0) / rows.length) : null;
                const concern = avg !== null && avg < 75;
                return (
                  <tr key={sid}>
                    <td className="tabular"><strong>{str(st.roll_no || sid)}</strong></td>
                    <td>{str(st.name)}</td>
                    <td className="tabular">{avg === null ? "—" : `${avg}%`}</td>
                    <td><StatusBadge value={concern ? "Attention Required" : "On Track"} /></td>
                    <td>
                      <button type="button" className="btn btn-sm btn-primary" onClick={() => { setTarget(st); setMNote(""); }}>
                        <Plus size={12} /> Log Meeting
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </SectionCard>

      {notes.length > 0 && (
        <SectionCard title={`Confidential Mentoring Log (${notes.length})`} subtitle="Persisted confidential faculty mentor records">
          <div className="stack" style={{ gap: 8 }}>
            {notes.map((n, i) => (
              <div key={n.id || i} className="list-item" style={{ alignItems: "flex-start" }}>
                <div>
                  <strong>{n.student}</strong> · <span className="pill info">{n.category}</span>
                  <div className="text-muted" style={{ fontSize: 12.5, marginTop: 4 }}>{n.note}</div>
                </div>
                <div className="text-muted tabular" style={{ fontSize: 12 }}>Meeting: {n.date}<br />Follow-up: {n.followUp}</div>
              </div>
            ))}
          </div>
        </SectionCard>
      )}

      <Modal open={Boolean(target)} title={target ? `Schedule Mentoring · ${str(target.name)}` : "Mentoring Note"} onClose={() => setTarget(null)}>
        <form onSubmit={handleSaveNote} className="stack" style={{ gap: 12 }}>
          <div className="grid-2">
            <div className="field"><label htmlFor="mn-date">Meeting Date</label><input id="mn-date" type="date" value={mDate} onChange={(e) => setMDate(e.target.value)} required /></div>
            <div className="field"><label htmlFor="mn-cat">Category</label><select id="mn-cat" value={mCat} onChange={(e) => setMCat(e.target.value)}><option>Academic Progress</option><option>Attendance Concern</option><option>Career Guidance</option><option>Personal Support</option></select></div>
          </div>
          <div className="field"><label htmlFor="mn-note">Confidential Notes</label><textarea id="mn-note" rows={3} value={mNote} onChange={(e) => setMNote(e.target.value)} required placeholder="Key observations & agreed action plan..." /></div>
          <div className="field"><label htmlFor="mn-fu">Follow-up Date</label><input id="mn-fu" type="date" value={mFollow} onChange={(e) => setMFollow(e.target.value)} /></div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setTarget(null)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving..." : "Save Note"}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

/* ─── 16. Student Requests ──────────────────────────────────────────────── */
export function FacultyStudentRequestsView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const requests = asArray(data.requests);
  const [selected, setSelected] = useState<FacultyRecord | null>(null);
  const [reply, setReply] = useState("");
  const [action, setAction] = useState("Respond");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!selected) return;
    const id = str(selected.id);
    setBusy(true);
    setErr("");
    try {
      const endpoint = action === "Forward to HOD"
        ? `/api/faculty/requests/${encodeURIComponent(id)}/forward`
        : `/api/faculty/requests/${encodeURIComponent(id)}/respond`;
      const res = await boltFetch<FacultyRecord>(endpoint, {
        method: "POST",
        body: JSON.stringify({ action, remarks: reply.trim() }),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Request update failed."));
      } else {
        setSelected(null);
        setNotice(`${action} submitted.`);
        onUpdated(`Student request ${action.toLowerCase()} complete.`);
      }
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Network error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Student Requests" subtitle="Review student queries, provide clarification, or escalate to HOD" />
      <InlineFeedback error={err} success={notice} onClearError={() => setErr("")} onClearSuccess={() => setNotice("")} />

      <SectionCard title={`Assigned Requests (${requests.length})`}>
        {requests.length === 0 ? (
          <EmptyState title="No student requests" description="Requests routed to you will appear here." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Student</th><th>Category</th><th>Description</th><th>Status</th><th>Action</th></tr></thead>
              <tbody>
                {requests.map((r) => (
                  <tr key={str(r.id)}>
                    <td className="tabular">{str(r.id).slice(0, 8)}</td>
                    <td className="tabular">{str(r.student_id)}</td>
                    <td><span className="pill info">{str(r.category)}</span></td>
                    <td style={{ maxWidth: 320 }}>{str(r.description)}</td>
                    <td><StatusBadge value={r.status || "Open"} /></td>
                    <td>
                      <button type="button" className="btn btn-sm" onClick={() => { setSelected(r); setReply(str(r.response, "")); }}>
                        <MessageSquare size={12} /> Review
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <Modal open={Boolean(selected)} title={selected ? `Request ${str(selected.id).slice(0, 8)}` : "Request"} onClose={() => setSelected(null)}>
        {selected && (
          <form onSubmit={handleSubmit} className="stack" style={{ gap: 12 }}>
            <div className="kv-grid" style={{ padding: 10, background: "var(--color-surface-subtle)", borderRadius: 8 }}>
              <div><div className="kv-key">Student</div><div className="kv-val">{str(selected.student_id)}</div></div>
              <div><div className="kv-key">Category</div><div className="kv-val">{str(selected.category)}</div></div>
              <div style={{ gridColumn: "1 / -1" }}><div className="kv-key">Description</div><div className="kv-val">{str(selected.description)}</div></div>
            </div>
            <div className="field">
              <label htmlFor="req-act">Action</label>
              <select id="req-act" value={action} onChange={(e) => setAction(e.target.value)}>
                <option>Respond</option><option>Request Clarification</option><option>Forward to HOD</option><option>Mark Resolved</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="req-reply">Remarks</label>
              <textarea id="req-reply" rows={3} value={reply} onChange={(e) => setReply(e.target.value)} required placeholder="Enter response or escalation remarks..." />
            </div>
            <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
              <button type="button" className="btn" onClick={() => setSelected(null)}>Cancel</button>
              <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving..." : "Submit Action"}</button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}

/* ─── 17. Faculty Leave ─────────────────────────────────────────────────── */
export function FacultyLeaveView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const leaves = asArray(data.leaves);
  const timetable = asArray(data.timetable);

  const [open, setOpen] = useState(false);
  const [lType, setLType] = useState("Casual Leave");
  const [fromDate, setFromDate] = useState("2027-01-12");
  const [toDate, setToDate] = useState("2027-01-13");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");

  async function handleApply(e: React.FormEvent) {
    e.preventDefault();
    if (toDate < fromDate) {
      setErr("End date must be on or after start date.");
      return;
    }
    if (reason.trim().length < 5) {
      setErr("Provide a clear leave reason (at least 5 characters).");
      return;
    }
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>("/api/faculty/leaves", {
        method: "POST",
        body: JSON.stringify({
          leave_type: lType,
          from_date: fromDate,
          to_date: toDate,
          reason: reason.trim(),
        }),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Failed to submit leave request."));
      } else {
        setOpen(false);
        setReason("");
        setNotice("Leave request submitted to HOD.");
        onUpdated("Faculty leave request submitted.");
      }
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Network error");
    } finally {
      setBusy(false);
    }
  }

  async function handleCancelLeave(id: string) {
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>(`/api/faculty/leaves/${encodeURIComponent(id)}/cancel`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Failed to cancel leave request."));
      } else {
        setNotice("Leave request cancelled.");
        onUpdated("Leave request cancelled.");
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
        title="Faculty Leave"
        subtitle="Apply for leave, review affected classes, and track HOD approval status"
        action={<button type="button" className="btn btn-sm btn-primary" onClick={() => setOpen(true)}><Plus size={13} /> Apply for Leave</button>}
      />
      <InlineFeedback error={err} success={notice} onClearError={() => setErr("")} onClearSuccess={() => setNotice("")} />

      <div className="kpi-grid">
        <KpiCard label="Total Applications" value={leaves.length} sub="Current record" icon={<Calendar size={16} />} />
        <KpiCard label="Pending Approval" value={leaves.filter((l) => str(l.status) === "Pending").length} sub="Awaiting HOD review" icon={<ClipboardList size={16} />} />
        <KpiCard label="Approved" value={leaves.filter((l) => str(l.status) === "Approved").length} sub="Sanctioned leave" icon={<CheckCircle2 size={16} />} tone="success" />
        <KpiCard label="Scheduled Classes" value={timetable.length} sub="Check substitutions before leave" icon={<AlertTriangle size={16} />} />
      </div>

      <SectionCard title={`Leave History (${leaves.length})`}>
        {leaves.length === 0 ? (
          <EmptyState title="No leave records" description="Your submitted leave requests will appear here." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>From</th><th>To</th><th>Reason</th><th>Status</th><th>Action</th></tr></thead>
              <tbody>
                {leaves.map((l) => (
                  <tr key={str(l.id)}>
                    <td className="tabular">{str(l.id).slice(0, 8)}</td>
                    <td className="tabular">{str(l.from_date)}</td>
                    <td className="tabular">{str(l.to_date)}</td>
                    <td>{str(l.reason)}</td>
                    <td><StatusBadge value={l.status || "Pending"} /></td>
                    <td>
                      {str(l.status).toLowerCase() === "pending" ? (
                        <button type="button" className="btn btn-sm" disabled={busy} onClick={() => handleCancelLeave(str(l.id))}>
                          Cancel
                        </button>
                      ) : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <Modal open={open} title="Apply for Faculty Leave" onClose={() => setOpen(false)}>
        <form onSubmit={handleApply} className="stack" style={{ gap: 12 }}>
          <div className="field">
            <label htmlFor="fl-type">Leave Type</label>
            <select id="fl-type" value={lType} onChange={(e) => setLType(e.target.value)}>
              <option>Casual Leave</option><option>Medical Leave</option><option>Academic / Conference Duty</option><option>Earned Leave</option>
            </select>
          </div>
          <div className="grid-2">
            <div className="field"><label htmlFor="fl-from">From Date</label><input id="fl-from" type="date" value={fromDate} onChange={(e) => setFromDate(e.target.value)} required /></div>
            <div className="field"><label htmlFor="fl-to">To Date</label><input id="fl-to" type="date" value={toDate} onChange={(e) => setToDate(e.target.value)} required /></div>
          </div>
          <div className="field">
            <label htmlFor="fl-reason">Reason</label>
            <textarea id="fl-reason" rows={3} value={reason} onChange={(e) => setReason(e.target.value)} required placeholder="State leave purpose and substitute class plan..." />
          </div>
          <div className="text-muted" style={{ fontSize: 12 }}>
            Affected timetable reference: <strong>{timetable.length}</strong> recurring weekly session(s) on file.
          </div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}><Send size={13} /> {busy ? "Submitting..." : "Submit Leave Request"}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

/* ─── 18. Attendance Correction Requests ────────────────────────────────── */
export function FacultyCorrectionsView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const corrections = asArray(data.attendance_corrections);
  const [statusFilter, setStatusFilter] = useState("All");
  const [selected, setSelected] = useState<FacultyRecord | null>(null);
  const [decision, setDecision] = useState("Recommend Approval");
  const [remarks, setRemarks] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");

  const filtered = useMemo(
    () => corrections.filter((c) => statusFilter === "All" || str(c.status) === statusFilter),
    [corrections, statusFilter]
  );

  async function handleDecide(e: React.FormEvent) {
    e.preventDefault();
    if (!selected) return;
    const id = str(selected.id);
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>(`/api/faculty/attendance-corrections/${encodeURIComponent(id)}/decide`, {
        method: "POST",
        body: JSON.stringify({ decision, remarks: remarks.trim() }),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Failed to submit decision."));
      } else {
        setSelected(null);
        setNotice(`Decision "${decision}" saved (${str(res.status)}).`);
        onUpdated(`Attendance correction ${str(res.status)}.`);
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
        title="Attendance Correction Requests"
        subtitle="Review student correction requests, check 48-hour lock status, and recommend/reject/escalate to HOD"
      />
      <InlineFeedback error={err} success={notice} onClearError={() => setErr("")} onClearSuccess={() => setNotice("")} />

      <SectionCard
        title={`Correction Requests (${filtered.length})`}
        action={
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="All">All Statuses</option>
            <option value="Pending">Pending</option>
            <option value="Submitted">Submitted</option>
            <option value="Under Review">Under Review</option>
            <option value="Escalated to HOD">Escalated to HOD</option>
            <option value="Approved">Approved</option>
            <option value="Rejected">Rejected</option>
          </select>
        }
      >
        {filtered.length === 0 ? (
          <EmptyState title="No correction requests" description="No attendance correction requests match the selected filter." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Student / Subject</th><th>Session</th><th>Change</th><th>Lock</th><th>Status</th><th>Action</th></tr></thead>
              <tbody>
                {filtered.map((c) => (
                  <tr key={str(c.id)}>
                    <td className="tabular">{str(c.id)}</td>
                    <td><strong>{str(c.student_id)}</strong><div className="text-muted" style={{ fontSize: 12 }}>{str(c.subject_code)}</div></td>
                    <td className="tabular">{str(c.session_date)}<div className="text-muted" style={{ fontSize: 12 }}>{str(c.period)}</div></td>
                    <td>{str(c.existing_status)} → <strong>{str(c.requested_status)}</strong></td>
                    <td>{c.day_locked ? <span className="pill warn" style={{ display: "inline-flex", alignItems: "center", gap: 4 }}><ShieldAlert size={11} /> &gt;48h Locked</span> : <span className="pill ok">Unlocked</span>}</td>
                    <td><StatusBadge value={c.status || "Pending"} /></td>
                    <td>
                      <button type="button" className="btn btn-sm" onClick={() => { setSelected(c); setRemarks(str(c.reviewer_response, "")); }}>
                        <Eye size={12} /> Review
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <Modal open={Boolean(selected)} title={selected ? `Review Correction · ${str(selected.id)}` : "Review"} onClose={() => setSelected(null)}>
        {selected && (
          <form onSubmit={handleDecide} className="stack" style={{ gap: 12 }}>
            <div className="kv-grid" style={{ padding: 10, background: "var(--color-surface-subtle)", borderRadius: 8 }}>
              <div><div className="kv-key">Student</div><div className="kv-val">{str(selected.student_id)}</div></div>
              <div><div className="kv-key">Subject & Period</div><div className="kv-val">{str(selected.subject_code)} · {str(selected.session_date)} ({str(selected.period)})</div></div>
              <div><div className="kv-key">Original → Requested</div><div className="kv-val">{str(selected.existing_status)} → <strong>{str(selected.requested_status)}</strong></div></div>
              <div><div className="kv-key">Lock Status</div><div className="kv-val">{selected.day_locked ? ">48h Locked (HOD required)" : "Within 48h window"}</div></div>
              <div style={{ gridColumn: "1 / -1" }}><div className="kv-key">Student Reason</div><div className="kv-val">{str(selected.reason)}</div></div>
            </div>
            <div className="field">
              <label htmlFor="ac-dec">Permitted Faculty Action</label>
              <select id="ac-dec" value={decision} onChange={(e) => setDecision(e.target.value)}>
                <option>Recommend Approval</option>
                <option>Escalate to HOD</option>
                <option>Request More Information</option>
                <option>Reject Request</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="ac-rem">Reviewer Remarks</label>
              <textarea id="ac-rem" rows={3} value={remarks} onChange={(e) => setRemarks(e.target.value)} required placeholder="Verify against roll sheet or biometric record..." />
            </div>
            <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
              <button type="button" className="btn" onClick={() => setSelected(null)}>Cancel</button>
              <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Submitting..." : "Submit Decision"}</button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}
