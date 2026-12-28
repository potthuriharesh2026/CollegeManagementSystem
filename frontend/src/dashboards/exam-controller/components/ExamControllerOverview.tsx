"use client";

import React, { useState } from "react";
import { Award, Bell, Building2, Calendar, ClipboardCheck, ClipboardList, Users } from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { DonutChart, KpiCard, SectionCard, StatusBadge, WelcomeBanner } from "@/components/ui/Primitives";

interface Props {
  data: Record<string, unknown>;
  notifs: Record<string, unknown>[];
  navigate: (moduleName: string) => void;
  openProfile: () => void;
  openNotifs: () => void;
  refresh: () => void;
}

export default function ExamControllerOverview({ data, notifs, navigate, openProfile, openNotifs, refresh }: Props) {
  const [msg, setMsg] = useState("");
  const profile = (data.profile || {}) as Record<string, unknown>;
  const inst = (data.institution || {}) as Record<string, unknown>;
  const kpis = (data.kpis || {}) as Record<string, unknown>;
  const cycles = (Array.isArray(data.exam_cycles) ? data.exam_cycles : []) as Record<string, unknown>[];
  const exams = (Array.isArray(data.exams) ? data.exams : []) as Record<string, unknown>[];
  const eligibility = (Array.isArray(data.eligibility) ? data.eligibility : []) as Record<string, unknown>[];
  const rooms = (Array.isArray(data.exam_rooms) ? data.exam_rooms : []) as Record<string, unknown>[];
  const duties = (Array.isArray(data.invigilation_duties) ? data.invigilation_duties : []) as Record<string, unknown>[];
  const incidents = (Array.isArray(data.exam_incidents) ? data.exam_incidents : []) as Record<string, unknown>[];
  const marks = (Array.isArray(data.internal_marks) ? data.internal_marks : []) as Record<string, unknown>[];
  const results = (Array.isArray(data.results) ? data.results : []) as Record<string, unknown>[];
  const revals = (Array.isArray(data.revaluation_requests) ? data.revaluation_requests : []) as Record<string, unknown>[];

  const cap = Number(kpis.room_capacity ?? 0);
  const alloc = Number(kpis.seats_allocated ?? 0);
  const seatPct = cap ? (alloc / cap) * 100 : 0;
  const reg = Number(kpis.registered_students ?? 0);
  const elig = Number(kpis.eligible_students ?? 0);
  const eligPct = reg ? (elig / reg) * 100 : 100;
  const marksPct = Number(kpis.marks_submission_pct ?? 0);

  async function trigger(endpoint: string, label: string) {
    try {
      await boltFetch(endpoint, { method: "POST", body: JSON.stringify({}) });
      setMsg(`${label} completed — connected dashboards notified.`);
      refresh();
    } catch (e) { setMsg(e instanceof Error ? e.message : "Action failed"); }
  }

  return (
    <div className="stack" style={{ gap: 18 }}>
      {msg && <div className="alert alert-info">{msg}</div>}

      <WelcomeBanner
        title={`Welcome back, ${String(profile.name || "Examination Controller")}`}
        subtitle={`Examination Cell · Academic Year: ${String(inst.academic_year || "2026-27")} · Active Cycle: ${String(cycles[0]?.name || "Regular Examinations")}`}
        status={String(cycles[0]?.status || "In Progress")}
        action={<button type="button" className="btn btn-primary btn-sm" onClick={openProfile}>View Profile</button>}
      />

      <section className="kpi-grid">
        <KpiCard label="Active Examinations" value={String(kpis.active_examinations ?? exams.length)} sub="Current cycle" icon={<Calendar size={16} />} onClick={() => navigate("Examination Calendar")} />
        <KpiCard label="Registered Students" value={reg} sub={`Eligible: ${elig}`} icon={<Users size={16} />} onClick={() => navigate("Exam Registration Management")} />
        <KpiCard label="Hall Tickets Issued" value={String(kpis.hall_tickets_issued ?? 0)} sub={`Of ${exams.length} exam(s)`} icon={<Award size={16} />} onClick={() => navigate("Hall Ticket Management")} />
        <KpiCard label="Marks Submission" value={`${marksPct}%`} sub={`${marks.length} record(s)`} icon={<ClipboardCheck size={16} />} onClick={() => navigate("Internal Marks Collection")} />
        <KpiCard label="Seats Allocated" value={`${alloc}/${cap}`} sub={`${rooms.length} room(s)`} icon={<Building2 size={16} />} onClick={() => navigate("Seating Arrangement")} />
        <KpiCard label="Pending Tasks" value={String(kpis.pending_tasks ?? 0)} sub="Require attention" icon={<ClipboardList size={16} />} badge={<StatusBadge value={Number(kpis.pending_tasks ?? 0) > 0 ? "Pending" : "Completed"} />} onClick={() => navigate("Examination Requests")} />
      </section>

      <SectionCard
        title="Examination Readiness Statistics"
        action={
          <div className="row" style={{ gap: 8 }}>
            <button type="button" className="btn btn-sm btn-primary" onClick={() => trigger("/api/exam-controller/hall-tickets/release", "Hall ticket release")}>Release Hall Tickets</button>
            <button type="button" className="btn btn-sm btn-secondary" onClick={() => trigger("/api/exam-controller/results/publish", "Submit results for Principal approval")}>Submit Results to Principal</button>
          </div>
        }
      >
        <div className="grid-3">
          <DonutChart percent={eligPct} color="var(--color-success)" label="Eligibility Verified" sub={`${elig}/${reg} students eligible`} />
          <DonutChart percent={seatPct} color="var(--color-primary)" label="Seating Utilization" sub={`${alloc}/${cap} seats allocated`} />
          <DonutChart percent={marksPct} color="var(--color-accent)" label="Marks Submission" sub={`${marks.length} evaluation record(s)`} />
        </div>
      </SectionCard>

      <div className="grid-2">
        <SectionCard title={`Before: Upcoming Examinations (${exams.length})`} action={<button type="button" className="btn btn-sm" onClick={() => navigate("Examination Timetable")}>Timetable</button>}>
          <div className="stack">
            {exams.map((ex, i) => (
              <div key={i} className="list-item">
                <div>
                  <div style={{ fontWeight: 600 }}>{String(ex.name)} · {String(ex.subject_code)}</div>
                  <div className="text-muted tabular" style={{ fontSize: 12.5 }}>Date: {String(ex.date)} · Hall Ticket: {String(ex.hall_ticket)}</div>
                </div>
                <StatusBadge value={ex.hall_ticket} />
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard title="Registration & Eligibility" action={<span className="badge">Rule: ≥75% Att + No Exam Fee Due</span>}>
          <div className="stack">
            {eligibility.map((e, i) => (
              <div key={i} className="list-item">
                <div>
                  <div style={{ fontWeight: 600 }}>{String(e.name)} ({String(e.student_id)})</div>
                  <div className="text-muted tabular" style={{ fontSize: 12.5 }}>Attendance: {String(e.attendance_pct)}% · Exam fee due: ₹{String(e.exam_fee_due)}</div>
                </div>
                <StatusBadge value={e.eligible ? "Eligible" : "Not Eligible"} />
              </div>
            ))}
          </div>
        </SectionCard>
      </div>

      <div className="grid-2">
        <SectionCard title={`During: Seating & Rooms (${rooms.length})`} action={<button type="button" className="btn btn-sm" onClick={() => navigate("Seating Arrangement")}>Manage Rooms</button>}>
          <div className="stack">
            {rooms.map((rm, i) => (
              <div key={i} className="list-item">
                <div>
                  <div style={{ fontWeight: 600 }}>{String(rm.id)} · {String(rm.block)} (Floor {String(rm.floor)})</div>
                  <div className="text-muted tabular" style={{ fontSize: 12.5 }}>{String(rm.benches)} benches × {String(rm.per_bench)}/bench</div>
                </div>
                <span className="badge tabular">{String(rm.allocated)}/{String(rm.capacity)} seats</span>
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard title="Invigilation & Incidents" action={<span className={incidents.length > 0 ? "pill err tabular" : "pill ok tabular"}>{incidents.length} incident(s)</span>}>
          <div className="stack">
            {duties.map((d, i) => (
              <div key={i} className="list-item">
                <div>
                  <div style={{ fontWeight: 600 }}>{String(d.room_id)} · {String(d.faculty_id)}</div>
                  <div className="text-muted tabular" style={{ fontSize: 12.5 }}>{String(d.exam_id)} · {String(d.session)}</div>
                </div>
                <StatusBadge value={d.status} />
              </div>
            ))}
          </div>
        </SectionCard>
      </div>

      <div className="grid-2">
        <SectionCard title="After: Results & Revaluation" action={<button type="button" className="btn btn-sm" onClick={() => navigate("Revaluation")}>View All</button>}>
          <div className="stack">
            {results.map((r, i) => (
              <div key={i} className="list-item">
                <div>
                  <div style={{ fontWeight: 600 }}>Semester {String(r.semester)}</div>
                  <div className="text-muted tabular" style={{ fontSize: 12.5 }}>SGPA: {String(r.sgpa)} · CGPA: {String(r.cgpa)} · Backlogs: {String(r.backlogs)}</div>
                </div>
                <StatusBadge value={r.status} />
              </div>
            ))}
            {revals.map((rv, i) => (
              <div key={`rv-${i}`} className="list-item">
                <div><div style={{ fontWeight: 600 }}>Revaluation: {String(rv.subject_code)}</div><div className="text-muted" style={{ fontSize: 12.5 }}>Student: {String(rv.student_id)}</div></div>
                <StatusBadge value={rv.status} />
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard title={`Notifications (${notifs.length})`} action={<button type="button" className="btn btn-sm" onClick={openNotifs}><Bell size={13} /> View All</button>}>
          {notifs.length === 0 ? (
            <p className="text-muted" style={{ margin: 0 }}>No examination notifications yet.</p>
          ) : (
            <div className="stack">
              {notifs.slice(0, 4).map((n, i) => (
                <button key={i} type="button" className="list-item" onClick={openNotifs}>
                  <div><div style={{ fontWeight: 600, fontSize: 13 }}>{String(n.title)}</div><div className="text-muted" style={{ fontSize: 12.5 }}>{String(n.message)}</div></div>
                </button>
              ))}
            </div>
          )}
        </SectionCard>
      </div>
    </div>
  );
}
