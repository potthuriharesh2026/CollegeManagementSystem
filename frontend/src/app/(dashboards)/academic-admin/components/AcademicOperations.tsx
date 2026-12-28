"use client";

import React, { useEffect, useState } from "react";
import { Bell, Calendar, ClipboardList, Plus, Send } from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import WeeklyTimetable from "@/components/shared/WeeklyTimetable";
import { KpiCard, Modal, SectionCard, StatusBadge } from "@/components/ui/Primitives";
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
} from "@/app/(dashboards)/faculty/components/FacultyShared";

/* ─── 17. Academic Calendar ─────────────────────────────────────────────── */
export function AcademicCalendarView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const cal = (data.academic_calendar || {}) as FacultyRecord;
  const holidays = asArray(cal.holidays);
  const nonWorking = asArray(cal.non_working_days);
  const events = asArray(cal.events);
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [eventType, setEventType] = useState("EXAM");
  const [date, setDate] = useState("2026-11-15");
  const [endDate, setEndDate] = useState("");
  const [isWorkingDay, setIsWorkingDay] = useState(true);
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  async function handleAddEvent(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      await boltFetch("/api/academic-admin/calendar/events", {
        method: "POST",
        body: JSON.stringify({
          title: title.trim(),
          event_type: eventType,
          start_date: date,
          end_date: endDate || date,
          is_working_day: isWorkingDay,
          description: description.trim() || undefined,
        }),
      });
      setOpen(false);
      setTitle("");
      setDescription("");
      setOk("Calendar event saved.");
      onUpdated("Calendar event saved.");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Failed to save calendar event.");
    } finally {
      setBusy(false);
    }
  }

  async function handlePublish() {
    setBusy(true);
    setErr("");
    try {
      await boltFetch("/api/academic-admin/calendar/publish", {
        method: "POST",
        body: JSON.stringify({}),
      });
      setOk("Academic calendar published.");
      onUpdated("Academic calendar published.");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Failed to publish calendar.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Academic Calendar"
        subtitle="Institutional working days, holidays, and examination windows"
        badge={cal.published ? "Published" : "Draft"}
        action={
          <div className="row" style={{ gap: 8 }}>
            <button type="button" className="btn btn-sm" disabled={busy} onClick={handlePublish}>Publish Calendar</button>
            <button type="button" className="btn btn-sm btn-primary" onClick={() => setOpen(true)}><Plus size={13} /> Add Event</button>
          </div>
        }
      />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />
      <div className="grid-2" style={{ alignItems: "start" }}>
        <SectionCard title={`Holidays (${holidays.length})`}>
          {holidays.length === 0 ? <EmptyState title="No holidays listed" description="Published institutional holidays appear here." /> : (
            <div className="stack" style={{ gap: 8 }}>
              {holidays.map((h, i) => (
                <div key={str(h.date, String(i))} className="list-item">
                  <span className="row" style={{ gap: 6 }}><Calendar size={13} /> <strong>{str(h.name || h.title)}</strong></span>
                  <span className="pill info tabular">{str(h.date)}</span>
                </div>
              ))}
            </div>
          )}
        </SectionCard>
        <SectionCard title={`Non-Working Days (${nonWorking.length})`}>
          {nonWorking.length === 0 ? <EmptyState title="No non-working days listed" description="Configured non-working dates block attendance marking." /> : (
            <div className="stack" style={{ gap: 8 }}>
              {nonWorking.map((n, i) => (
                <div key={str(n.date, String(i))} className="list-item">
                  <strong>{str(n.reason || n.name || "Non-working Day")}</strong>
                  <span className="pill warn tabular">{str(n.date)}</span>
                </div>
              ))}
            </div>
          )}
        </SectionCard>
      </div>

      <SectionCard title={`Academic Events (${events.length})`}>
        {events.length === 0 ? <EmptyState title="No calendar events yet" description="Add exam windows, holidays, or academic milestones." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Title</th><th>Type</th><th>Start</th><th>End</th><th>Working Day</th></tr></thead>
              <tbody>
                {events.map((ev, i) => (
                  <tr key={str(ev.id, String(i))}>
                    <td><strong>{str(ev.title)}</strong></td>
                    <td><span className="pill info">{str(ev.event_type, "EVENT")}</span></td>
                    <td className="tabular">{str(ev.start_date || ev.date)}</td>
                    <td className="tabular">{str(ev.end_date || ev.start_date || ev.date)}</td>
                    <td>{ev.is_working_day ? "Yes" : "No"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <Modal open={open} title="Add Calendar Event" onClose={() => setOpen(false)}>
        <form onSubmit={handleAddEvent} className="stack" style={{ gap: 12 }}>
          <div className="field"><label htmlFor="cal-title">Title</label><input id="cal-title" value={title} onChange={(e) => setTitle(e.target.value)} required placeholder="End Semester Examinations" /></div>
          <div className="grid-3">
            <div className="field">
              <label htmlFor="cal-type">Type</label>
              <select id="cal-type" value={eventType} onChange={(e) => setEventType(e.target.value)}>
                <option value="HOLIDAY">HOLIDAY</option>
                <option value="EXAM">EXAM</option>
                <option value="REGISTRATION">REGISTRATION</option>
                <option value="EVENT">EVENT</option>
              </select>
            </div>
            <div className="field"><label htmlFor="cal-start">Start Date</label><input id="cal-start" type="date" value={date} onChange={(e) => setDate(e.target.value)} required /></div>
            <div className="field"><label htmlFor="cal-end">End Date</label><input id="cal-end" type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} /></div>
          </div>
          <div className="field"><label htmlFor="cal-desc">Description</label><input id="cal-desc" value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Optional notes" /></div>
          <label className="row" style={{ gap: 8, fontSize: 13 }}>
            <input type="checkbox" checked={isWorkingDay} onChange={(e) => setIsWorkingDay(e.target.checked)} />
            Counts as a working day
          </label>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Save Event"}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

/* ─── 18. Academic Timetable Management (LIVE: POST /api/academic-admin/timetable) ─ */
export function AcademicTimetableView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const subjects = asArray(data.subjects);
  const [open, setOpen] = useState(false);
  const [day, setDay] = useState("Thu");
  const [period, setPeriod] = useState("14:00-15:00");
  const [subjectCode, setSubjectCode] = useState(str(subjects[0]?.code, "CS501"));
  const [room, setRoom] = useState("LH-205");
  const [faculty, setFaculty] = useState("Dr. Ananya Iyer");
  const [section, setSection] = useState("A");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  async function handlePublish(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>("/api/academic-admin/timetable", {
        method: "POST",
        body: JSON.stringify({ day, period, subject_code: subjectCode, room: room.trim(), faculty: faculty.trim(), section: section.trim() || "A" }),
      });
      if (res.ok === false || res.error) setErr(str(res.error, "Timetable slot rejected (clash check)."));
      else {
        setOpen(false);
        const msg = `Published ${subjectCode} on ${day} ${period} (${room.trim()}, Sec ${section.trim() || "A"}).`;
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
        title="Academic Timetable Management"
        subtitle="Publish conflict-free class slots (server rejects room, faculty, and section clashes)"
        action={<button type="button" className="btn btn-sm btn-primary" onClick={() => setOpen(true)}><Plus size={13} /> Add Timetable Slot</button>}
      />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />
      <WeeklyTimetable data={data} subtitle="Published Institutional Schedule" />

      <Modal open={open} title="Publish Timetable Slot" onClose={() => setOpen(false)}>
        <form onSubmit={handlePublish} className="stack" style={{ gap: 12 }}>
          <div className="grid-2">
            <div className="field"><label htmlFor="tt-day">Day</label><select id="tt-day" value={day} onChange={(e) => setDay(e.target.value)}>{["Mon", "Tue", "Wed", "Thu", "Fri"].map((d) => <option key={d}>{d}</option>)}</select></div>
            <div className="field"><label htmlFor="tt-per">Period</label><select id="tt-per" value={period} onChange={(e) => setPeriod(e.target.value)}>{["08:00-09:00", "09:00-10:00", "10:00-11:00", "11:00-12:00", "13:00-14:00", "14:00-15:00", "15:00-16:00"].map((p) => <option key={p}>{p}</option>)}</select></div>
          </div>
          <div className="field"><label htmlFor="tt-sub">Subject</label><select id="tt-sub" value={subjectCode} onChange={(e) => setSubjectCode(e.target.value)}>{subjects.map((s) => <option key={str(s.code)} value={str(s.code)}>{str(s.code)} — {str(s.name)}</option>)}</select></div>
          <div className="grid-3">
            <div className="field"><label htmlFor="tt-room">Room</label><input id="tt-room" value={room} onChange={(e) => setRoom(e.target.value)} required /></div>
            <div className="field"><label htmlFor="tt-fac">Faculty Name</label><input id="tt-fac" value={faculty} onChange={(e) => setFaculty(e.target.value)} required /></div>
            <div className="field"><label htmlFor="tt-sec">Section</label><input id="tt-sec" value={section} onChange={(e) => setSection(e.target.value)} required /></div>
          </div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Publishing..." : "Publish Slot"}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

/* ─── 19. Academic Progression ──────────────────────────────────────────── */
export function AcademicProgressionView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const kpis = (data.kpis || {}) as FacultyRecord;
  const [candidates, setCandidates] = useState<FacultyRecord[]>([]);
  const [history, setHistory] = useState<FacultyRecord[]>([]);
  const [fromSem, setFromSem] = useState("1");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  async function loadProgression() {
    try {
      const res = await boltFetch<{ candidates?: FacultyRecord[]; history?: FacultyRecord[] }>("/api/academic-admin/progression");
      setCandidates(asArray(res.candidates));
      setHistory(asArray(res.history));
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Failed to load progression queue.");
    }
  }

  useEffect(() => {
    void loadProgression();
  }, []);

  async function handlePromote(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<{ promoted?: number; promoted_count?: number }>("/api/academic-admin/progression/promote", {
        method: "POST",
        body: JSON.stringify({ from_semester: Number(fromSem) }),
      });
      const count = num(res.promoted ?? res.promoted_count, 0);
      setOk(`Promoted ${count} eligible student(s) from Semester ${fromSem}.`);
      onUpdated(`Promoted ${count} student(s) from Semester ${fromSem}.`);
      await loadProgression();
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Promotion failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Academic Progression"
        subtitle="Semester promotion eligibility driven strictly by officially published results"
        action={
          <form onSubmit={handlePromote} className="row" style={{ gap: 8 }}>
            <input type="number" min={1} max={9} value={fromSem} onChange={(e) => setFromSem(e.target.value)} style={{ width: 80 }} aria-label="From semester" />
            <button type="submit" className="btn btn-sm btn-primary" disabled={busy}>
              {busy ? "Promoting…" : "Promote Eligible"}
            </button>
          </form>
        }
      />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />
      <div className="kpi-grid">
        <KpiCard label="Enrolled Students" value={num(kpis.enrolled_students)} sub="Eligible pool reference" />
        <KpiCard label="Eligible Queue" value={candidates.length} sub="Ready for semester promotion" />
        <KpiCard label="Progression History" value={history.length} sub="Recorded promotions" />
      </div>

      <SectionCard title={`Progression Queue (${candidates.length})`}>
        {candidates.length === 0 ? (
          <EmptyState title="No progression candidates" description="Students eligible for semester promotion appear here." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Roll No</th><th>Student</th><th>Current Sem</th><th>Next Sem</th><th>SGPA / CGPA</th><th>Eligibility</th></tr></thead>
              <tbody>
                {candidates.map((c, i) => (
                  <tr key={str(c.id || c.student_user_id || c.roll_no, String(i))}>
                    <td className="tabular"><strong>{str(c.roll_no)}</strong></td>
                    <td>{str(c.name || c.student_name)}</td>
                    <td className="tabular">Sem {num(c.current_semester)}</td>
                    <td className="tabular">Sem {num(c.next_semester, num(c.current_semester) + 1)}</td>
                    <td className="tabular">{str(c.sgpa, "—")} / {str(c.cgpa, "—")}</td>
                    <td><StatusBadge value={c.eligible ? "Eligible" : "Hold"} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      {history.length > 0 ? (
        <SectionCard title={`Recent Progression Log (${history.length})`}>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Student ID</th><th>From → To</th><th>Outcome</th></tr></thead>
              <tbody>
                {history.map((h, i) => (
                  <tr key={str(h.id, String(i))}>
                    <td className="tabular">{str(h.student_name || h.roll_no || h.student_user_id)}</td>
                    <td className="tabular">Sem {num(h.from_semester)} → Sem {num(h.to_semester)}</td>
                    <td><StatusBadge value={str(h.outcome || h.decision, "PROMOTED")} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>
      ) : null}
    </div>
  );
}

/* ─── 20. Academic Requests ─────────────────────────────────────────────── */
export function AcademicRequestsView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const admissions = asArray(data.admissions).filter((a) => str(a.status) !== "Confirmed");
  const unassigned = asArray(data.unassigned_subjects);
  const [requests, setRequests] = useState<FacultyRecord[]>([]);
  const [selected, setSelected] = useState<FacultyRecord | null>(null);
  const [decision, setDecision] = useState("Approved");
  const [remarks, setRemarks] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  async function loadRequests() {
    try {
      const res = await boltFetch<{ requests?: FacultyRecord[] }>("/api/academic-admin/requests");
      setRequests(asArray(res.requests));
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Failed to load academic requests.");
    }
  }

  useEffect(() => {
    void loadRequests();
  }, []);

  async function handleDecide(e: React.FormEvent) {
    e.preventDefault();
    if (!selected) return;
    setBusy(true);
    setErr("");
    try {
      await boltFetch(`/api/academic-admin/requests/${str(selected.id)}/decide`, {
        method: "POST",
        body: JSON.stringify({ decision, remarks: remarks.trim() || "Reviewed by Academic Admin." }),
      });
      setSelected(null);
      setRemarks("");
      setOk(`Request ${decision.toLowerCase()}.`);
      onUpdated(`Academic request ${decision.toLowerCase()}.`);
      await loadRequests();
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Failed to process request.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Academic Requests" subtitle="Pending admission mappings, subject allocation gaps, and academic requests" />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />

      <SectionCard title={`Submitted Requests (${requests.length})`}>
        {requests.length === 0 ? <EmptyState title="No academic requests" description="Student and faculty academic requests appear here." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Title</th><th>Requester</th><th>Type</th><th>Status</th><th>Action</th></tr></thead>
              <tbody>
                {requests.map((r) => (
                  <tr key={str(r.id)}>
                    <td><strong>{str(r.title || r.subject || r.id)}</strong></td>
                    <td>{str(r.requester_name || r.student_id || "—")}</td>
                    <td>{str(r.request_type || r.category, "Academic")}</td>
                    <td><StatusBadge value={r.status || "Pending"} /></td>
                    <td>
                      <button type="button" className="btn btn-sm" onClick={() => setSelected(r)}>Review</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <div className="grid-2" style={{ alignItems: "start" }}>
        <SectionCard title={`Pending Admissions (${admissions.length})`}>
          {admissions.length === 0 ? <EmptyState title="All admissions mapped" description="Zero pending admission records." /> : admissions.map((a) => (
            <div key={str(a.id)} className="list-item" style={{ marginBottom: 6 }}>
              <span><strong>{str(a.name || a.id)}</strong> · {str(a.course)}</span>
              <StatusBadge value={a.status || "Pending"} />
            </div>
          ))}
        </SectionCard>
        <SectionCard title={`Unassigned Subjects (${unassigned.length})`}>
          {unassigned.length === 0 ? <EmptyState title="All subjects allocated" description="Every subject has an assigned faculty member." /> : unassigned.map((s) => (
            <div key={str(s.code)} className="list-item" style={{ marginBottom: 6 }}>
              <span><strong>{str(s.code)}</strong> · {str(s.name)}</span>
              <span className="pill warn">Unassigned</span>
            </div>
          ))}
        </SectionCard>
      </div>

      <Modal open={Boolean(selected)} title="Decide Academic Request" onClose={() => setSelected(null)}>
        <form onSubmit={handleDecide} className="stack" style={{ gap: 12 }}>
          <div className="field">
            <label htmlFor="req-dec">Decision</label>
            <select id="req-dec" value={decision} onChange={(e) => setDecision(e.target.value)}>
              <option value="Approved">Approve</option>
              <option value="Rejected">Reject</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="req-rem">Remarks</label>
            <input id="req-rem" value={remarks} onChange={(e) => setRemarks(e.target.value)} placeholder="Decision rationale" />
          </div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setSelected(null)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Submit Decision"}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

/* ─── 21. Academic Notifications (LIVE: POST /api/academic-admin/notices) ─ */
export function AcademicNotificationsView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const notices = asArray(data.notices);
  const [title, setTitle] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  async function publish(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim() || !message.trim()) {
      setErr("Title and message are required.");
      return;
    }
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>("/api/academic-admin/notices", {
        method: "POST",
        body: JSON.stringify({ title: title.trim(), message: message.trim() }),
      });
      if (res.ok === false || res.error) setErr(str(res.error, "Failed to publish notice."));
      else {
        setTitle("");
        setMessage("");
        setOk("Notice broadcast to all dashboards.");
        onUpdated("Academic notice published.");
      }
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Network error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Academic Notifications" subtitle="Publish institution-wide academic notices (currently broadcasts to audience 'all')" />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />
      <div className="grid-2" style={{ alignItems: "start" }}>
        <SectionCard title="Publish Notice" subtitle="Targeted audience selection requires backend support">
          <form onSubmit={publish} className="stack" style={{ gap: 12 }}>
            <div className="field"><label htmlFor="an-t">Title</label><input id="an-t" value={title} onChange={(e) => setTitle(e.target.value)} required placeholder="e.g., Semester 5 Timetable Published" /></div>
            <div className="field"><label htmlFor="an-m">Message</label><textarea id="an-m" rows={4} value={message} onChange={(e) => setMessage(e.target.value)} required placeholder="Announcement details..." /></div>
            <button type="submit" className="btn btn-primary" disabled={busy}><Send size={13} /> {busy ? "Publishing..." : "Publish to All Dashboards"}</button>
          </form>
        </SectionCard>
        <SectionCard title={`Recent Notices (${notices.length})`}>
          {notices.length === 0 ? <EmptyState title="No notices yet" description="Published academic notices appear here." /> : (
            <div className="stack" style={{ gap: 8 }}>
              {notices.map((n, i) => (
                <div key={str(n.id, String(i))} className="list-item" style={{ alignItems: "flex-start" }}>
                  <div>
                    <div className="row" style={{ gap: 6 }}><Bell size={13} /> <strong>{str(n.title)}</strong></div>
                    <p className="text-muted" style={{ margin: "4px 0 0", fontSize: 12.5 }}>{str(n.message)}</p>
                  </div>
                  <span className="text-muted tabular" style={{ fontSize: 11.5 }}>{str(n.created_at).slice(0, 10)}</span>
                </div>
              ))}
            </div>
          )}
        </SectionCard>
      </div>
    </div>
  );
}

/* ─── 22. Academic Reports ──────────────────────────────────────────────── */
export function AcademicReportsView({ data }: { data: FacultyRecord }) {
  const courses = asArray(data.courses);
  const subjects = asArray(data.subjects);
  const allocations = asArray(data.allocations);
  const batches = asArray(data.batches);
  const [kind, setKind] = useState<"courses" | "subjects" | "allocations" | "batches">("courses");

  function doExport() {
    if (kind === "courses") csvDownload("academic_courses.csv", ["ID", "Course", "Branch", "Regulation", "Duration"], courses.map((c) => [str(c.id), str(c.course), str(c.branch), str(c.regulation), num(c.duration_years, 4)]));
    else if (kind === "subjects") csvDownload("academic_subjects.csv", ["Code", "Name", "Department", "Type", "Semester", "Credits"], subjects.map((s) => [str(s.code), str(s.name), str(s.department_id), str(s.type), num(s.semester), num(s.credits)]));
    else if (kind === "allocations") csvDownload("academic_allocations.csv", ["ID", "Subject", "Faculty", "Section", "Semester"], allocations.map((a) => [str(a.id), str(a.subject_code), str(a.faculty_id), str(a.section), num(a.semester)]));
    else csvDownload("academic_batches.csv", ["ID", "Name", "Course", "Branch", "Sem", "Section", "Strength"], batches.map((b) => [str(b.id), str(b.name), str(b.course), str(b.branch), num(b.semester), str(b.section), num(b.strength)]));
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Academic Reports" subtitle="Export live academic structure, subjects, allocations, and batch summaries" action={<ExportButtons onCsv={doExport} onPrint={() => window.print()} />} />
      <div className="kpi-grid">
        <KpiCard label="Courses / Branches" value={courses.length} icon={<ClipboardList size={16} />} />
        <KpiCard label="Subjects" value={subjects.length} />
        <KpiCard label="Allocations" value={allocations.length} />
        <KpiCard label="Batches" value={batches.length} />
      </div>
      <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
        {(["courses", "subjects", "allocations", "batches"] as const).map((k) => (
          <button key={k} type="button" className={`btn btn-sm ${kind === k ? "btn-primary" : "btn-outline"}`} onClick={() => setKind(k)}>
            {k[0].toUpperCase() + k.slice(1)}
          </button>
        ))}
      </div>
      <SectionCard title={`Export Ready (${kind})`}>
        <p className="text-muted" style={{ margin: 0, fontSize: 13 }}>
          Click <strong>Export CSV</strong> or <strong>Print / PDF</strong> above to export{" "}
          <strong>{kind === "courses" ? courses.length : kind === "subjects" ? subjects.length : kind === "allocations" ? allocations.length : batches.length}</strong> live record(s).
        </p>
      </SectionCard>
    </div>
  );
}
