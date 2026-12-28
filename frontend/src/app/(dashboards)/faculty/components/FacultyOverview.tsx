"use client";

import React from "react";
import { Bell, BookOpen, Calendar, ClipboardCheck, ClipboardList, Users } from "lucide-react";
import { DonutChart, KpiCard, SectionCard, StatusBadge, WelcomeBanner } from "@/components/ui/Primitives";

interface Props {
  data: Record<string, unknown>;
  notifs: Record<string, unknown>[];
  navigate: (moduleName: string) => void;
  openProfile: () => void;
  openNotifs: () => void;
}

export default function FacultyOverview({ data, notifs, navigate, openProfile, openNotifs }: Props) {
  const profile = (data.profile || {}) as Record<string, unknown>;
  const kpis = (data.kpis || {}) as Record<string, unknown>;
  const subjects = (Array.isArray(data.subjects) ? data.subjects : []) as Record<string, unknown>[];
  const students = (Array.isArray(data.students) ? data.students : []) as Record<string, unknown>[];
  const timetable = (Array.isArray(data.timetable) ? data.timetable : []) as Record<string, unknown>[];
  const attendance = (Array.isArray(data.attendance) ? data.attendance : []) as Record<string, unknown>[];
  const assignments = (Array.isArray(data.assignments) ? data.assignments : []) as Record<string, unknown>[];
  const submissions = (Array.isArray(data.submissions) ? data.submissions : []) as Record<string, unknown>[];
  const marks = (Array.isArray(data.internal_marks) ? data.internal_marks : []) as Record<string, unknown>[];
  const exams = (Array.isArray(data.exams) ? data.exams : []) as Record<string, unknown>[];
  const requests = (Array.isArray(data.requests) ? data.requests : []) as Record<string, unknown>[];
  const naac = (Array.isArray(data.naac_evidence) ? data.naac_evidence : []) as Record<string, unknown>[];
  const leaves = (Array.isArray(data.leaves) ? data.leaves : []) as Record<string, unknown>[];

  const evalDone = submissions.filter((s) => s.marks != null).length;
  const evalPct = submissions.length ? (evalDone / submissions.length) * 100 : 100;
  const naacVerified = naac.filter((n) => n.hod_status === "Verified").length;
  const naacPct = naac.length ? (naacVerified / naac.length) * 100 : 100;
  const healthyAttPct = attendance.length
    ? ((attendance.length - attendance.filter((a) => a.shortage).length) / attendance.length) * 100
    : 100;

  return (
    <div className="stack" style={{ gap: 18 }}>
      <WelcomeBanner
        title={`Welcome back, ${String(profile.name || "Faculty")}`}
        subtitle={`Department: ${String(profile.department_id || "—")} · ${String(profile.designation || "Faculty")} · Employee ID: ${String(profile.emp_id || profile.id || "—")}`}
        status={String(profile.status || "Active")}
        action={<button type="button" className="btn btn-primary btn-sm" onClick={openProfile}>View Full Profile</button>}
      />

      <section className="kpi-grid">
        <KpiCard label="Assigned Subjects" value={String(kpis.assigned_subjects ?? subjects.length)} sub="Current semester" icon={<BookOpen size={16} />} onClick={() => navigate("My Departments and Subjects")} />
        <KpiCard label="Assigned Students" value={String(kpis.assigned_students ?? students.length)} sub="Across department" icon={<Users size={16} />} onClick={() => navigate("My Students")} />
        <KpiCard label="Today's Classes" value={String(kpis.todays_classes ?? timetable.length)} sub="Scheduled sessions" icon={<Calendar size={16} />} onClick={() => navigate("Class Timetable")} />
        <KpiCard
          label="Pending Tasks"
          value={String(kpis.pending_tasks ?? 0)}
          sub={Number(kpis.pending_tasks ?? 0) > 0 ? "Action required" : "All clear"}
          icon={<ClipboardList size={16} />}
          badge={<StatusBadge value={Number(kpis.pending_tasks ?? 0) > 0 ? "Pending" : "Completed"} />}
          onClick={() => navigate("Assignment Management")}
        />
      </section>

      <SectionCard title="Teaching & Workload Statistics" action={<span className="badge">Live Data</span>}>
        <div className="grid-3">
          <DonutChart percent={healthyAttPct} color="var(--color-primary)" label="Attendance Health" sub={`${attendance.length - attendance.filter((a) => a.shortage).length}/${attendance.length} records ≥75%`} />
          <DonutChart percent={evalPct} color="var(--color-accent)" label="Evaluations Completed" sub={`${evalDone}/${submissions.length} submissions graded`} />
          <DonutChart percent={naacPct} color="var(--color-success)" label="NAAC Verified" sub={`${naacVerified}/${naac.length} evidence items`} />
        </div>
      </SectionCard>

      <div className="grid-2">
        <SectionCard
          title={`Today's Timetable (${timetable.length})`}
          action={<button type="button" className="btn btn-sm btn-primary" onClick={() => navigate("Attendance Management")}><ClipboardCheck size={13} /> Mark Attendance</button>}
        >
          <div className="stack">
            {timetable.map((cls, i) => (
              <div key={i} className="list-item">
                <div>
                  <div style={{ fontWeight: 600 }}>{String(cls.subject_code)} · {String(cls.room)}</div>
                  <div className="text-muted tabular" style={{ fontSize: 12.5 }}>{String(cls.day)} {String(cls.period)}</div>
                </div>
                <StatusBadge value={i === 0 ? "In Progress" : "Scheduled"} />
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard
          title="Attendance Summary & 48h Lock"
          action={<span className={Number(kpis.shortage_students ?? 0) > 0 ? "pill err tabular" : "pill ok tabular"}>{String(kpis.shortage_students ?? 0)} Shortage(s)</span>}
        >
          <div className="stack">
            {attendance.map((r, i) => {
              const pct = Number(r.percentage ?? 0);
              return (
                <div key={i} className="list-item">
                  <span style={{ fontWeight: 600 }}>{String(r.subject_code)} · {String(r.student_id)}</span>
                  <div className="row" style={{ gap: 6 }}>
                    <span className={r.locked ? "pill warn" : "badge"}>{r.locked ? "Locked (>48h)" : "Editable"}</span>
                    <span className="text-muted tabular" style={{ fontSize: 12 }}>{String(r.attended)}/{String(r.conducted)}</span>
                    <span className={pct < 75 ? "pill err tabular" : "pill ok tabular"}>{pct}%</span>
                  </div>
                </div>
              );
            })}
          </div>
        </SectionCard>
      </div>

      <div className="grid-2">
        <SectionCard
          title="Assignments & Evaluation"
          action={<button type="button" className="btn btn-sm" onClick={() => navigate("Assignment Management")}>View All</button>}
        >
          <div className="kv-grid" style={{ marginBottom: 12 }}>
            <div><div className="kv-key">Active</div><div className="kv-val tabular">{assignments.length}</div></div>
            <div><div className="kv-key">Submissions</div><div className="kv-val tabular">{submissions.length}</div></div>
            <div><div className="kv-key">Pending Eval</div><div className="kv-val tabular">{String(kpis.pending_evaluations ?? 0)}</div></div>
          </div>
          <div className="stack">
            {assignments.slice(0, 3).map((a, i) => (
              <div key={i} className="list-item">
                <div>
                  <div style={{ fontWeight: 600 }}>{String(a.title)}</div>
                  <div className="text-muted tabular" style={{ fontSize: 12.5 }}>{String(a.subject_code)} · Due {String(a.due_date)}</div>
                </div>
                <span className="badge tabular">{String(a.max_marks)} pts</span>
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard
          title="Internal Assessment & Marks"
          action={<button type="button" className="btn btn-sm" onClick={() => navigate("Internal Assessment")}>Enter Marks</button>}
        >
          <div className="stack">
            {marks.map((m, i) => (
              <div key={i} className="list-item">
                <div>
                  <div style={{ fontWeight: 600 }}>{String(m.subject_code)} · {String(m.exam)}</div>
                  <div className="text-muted" style={{ fontSize: 12.5 }}>Student: {String(m.student_id)}</div>
                </div>
                <span className="pill ok tabular">{String(m.marks)}/{String(m.max_marks)}</span>
              </div>
            ))}
          </div>
        </SectionCard>
      </div>

      <div className="grid-2">
        <SectionCard
          title={`My Subjects & Classes (${subjects.length})`}
          action={<button type="button" className="btn btn-sm" onClick={() => navigate("My Departments and Subjects")}>Open</button>}
        >
          <div className="stack">
            {subjects.map((s, i) => (
              <div key={i} className="list-item">
                <div>
                  <div style={{ fontWeight: 600 }}>{String(s.code)} — {String(s.name)}</div>
                  <div className="text-muted tabular" style={{ fontSize: 12.5 }}>Sem {String(s.semester)} · {String(s.credits)} credits</div>
                </div>
                <span className="badge">{String(s.type)}</span>
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard
          title="Examination Duties & Leaves"
          action={<button type="button" className="btn btn-sm" onClick={() => navigate("Faculty Leave")}>Manage</button>}
        >
          <div className="stack">
            {exams.slice(0, 2).map((ex, i) => (
              <div key={i} className="list-item">
                <div>
                  <div style={{ fontWeight: 600 }}>{String(ex.name)} · {String(ex.subject_code)}</div>
                  <div className="text-muted tabular" style={{ fontSize: 12.5 }}>Date: {String(ex.date)}</div>
                </div>
                <StatusBadge value="Assigned" />
              </div>
            ))}
            {leaves.slice(0, 2).map((l, i) => (
              <div key={`lv-${i}`} className="list-item">
                <div>
                  <div style={{ fontWeight: 600 }}>Leave: {String(l.reason)}</div>
                  <div className="text-muted tabular" style={{ fontSize: 12.5 }}>{String(l.from_date)} to {String(l.to_date)}</div>
                </div>
                <StatusBadge value={l.status} />
              </div>
            ))}
          </div>
        </SectionCard>
      </div>

      <div className="grid-2">
        <SectionCard
          title="Student Requests & NAAC Contributions"
          action={<button type="button" className="btn btn-sm" onClick={() => navigate("Reports")}>Submit Evidence</button>}
        >
          <div className="stack">
            {requests.slice(0, 2).map((r, i) => (
              <div key={i} className="list-item">
                <div>
                  <div style={{ fontWeight: 600 }}>{String(r.category)}</div>
                  <div className="text-muted" style={{ fontSize: 12.5 }}>{String(r.description)}</div>
                </div>
                <StatusBadge value={r.status} />
              </div>
            ))}
            {naac.slice(0, 2).map((e, i) => (
              <div key={`na-${i}`} className="list-item">
                <div>
                  <div style={{ fontWeight: 600 }}>{String(e.title)}</div>
                  <div className="text-muted" style={{ fontSize: 12.5 }}>{String(e.criterion)}</div>
                </div>
                <StatusBadge value={e.hod_status} />
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard
          title={`Notifications (${notifs.length})`}
          action={<button type="button" className="btn btn-sm" onClick={openNotifs}><Bell size={13} /> View All</button>}
        >
          {notifs.length === 0 ? (
            <p className="text-muted" style={{ margin: 0 }}>No notifications yet.</p>
          ) : (
            <div className="stack">
              {notifs.slice(0, 4).map((n, i) => (
                <button key={i} type="button" className="list-item" onClick={openNotifs}>
                  <div>
                    <div style={{ fontWeight: 600, fontSize: 13 }}>{String(n.title)}</div>
                    <div className="text-muted" style={{ fontSize: 12.5 }}>{String(n.message)}</div>
                  </div>
                </button>
              ))}
            </div>
          )}
        </SectionCard>
      </div>
    </div>
  );
}
