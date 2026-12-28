"use client";

import React, { useState } from "react";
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
  PendingApiBanner,
  str,
} from "@/app/(dashboards)/faculty/components/FacultyShared";

/* ─── 17. Academic Calendar ─────────────────────────────────────────────── */
export function AcademicCalendarView({ data }: { data: FacultyRecord }) {
  const cal = (data.academic_calendar || {}) as FacultyRecord;
  const holidays = asArray(cal.holidays);
  const nonWorking = asArray(cal.non_working_days);

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Academic Calendar" subtitle="Institutional working days, holidays, and examination windows" badge="API Pending (Write)" />
      <PendingApiBanner endpoints={["POST /api/academic-admin/calendar/events", "POST /api/academic-admin/calendar/publish"]} note="Holidays and non-working days load read-only from GET /api/academic-admin/dashboard." />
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
export function AcademicProgressionView({ data }: { data: FacultyRecord }) {
  const kpis = (data.kpis || {}) as FacultyRecord;
  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Academic Progression" subtitle="Semester promotion eligibility driven strictly by officially published results" badge="API Pending" />
      <PendingApiBanner endpoints={["GET /api/academic-admin/progression", "POST /api/academic-admin/progression/promote"]} note="Only Examination Controller publishes official results; Academic Admin promotes eligible students once the progression API is live." />
      <div className="kpi-grid">
        <KpiCard label="Enrolled Students" value={num(kpis.enrolled_students)} sub="Eligible pool reference" />
        <KpiCard label="Active Courses" value={num(kpis.courses)} sub="Across institution" />
      </div>
      <SectionCard title="Progression Queue">
        <EmptyState title="Progression API pending" description="Published semester results from Examination Controller will populate promotion eligibility here." />
      </SectionCard>
    </div>
  );
}

/* ─── 20. Academic Requests ─────────────────────────────────────────────── */
export function AcademicRequestsView({ data }: { data: FacultyRecord }) {
  const admissions = asArray(data.admissions).filter((a) => str(a.status) !== "Confirmed");
  const unassigned = asArray(data.unassigned_subjects);

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Academic Requests" subtitle="Pending admission mappings, subject allocation gaps, and academic requests" badge="API Pending (Decide)" />
      <PendingApiBanner endpoints={["GET /api/academic-admin/requests", "POST /api/academic-admin/requests/{id}/decide"]} note="Shows live pending mappings and unassigned subjects." />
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
