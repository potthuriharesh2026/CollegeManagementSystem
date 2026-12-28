"use client";

import React from "react";
import { Bell, BookOpen, ClipboardList, GraduationCap, Users } from "lucide-react";
import { DonutChart, KpiCard, ProgressBarRow, SectionCard, StatusBadge, WelcomeBanner } from "@/components/ui/Primitives";

interface Props {
  data: Record<string, unknown>;
  notifs: Record<string, unknown>[];
  navigate: (moduleName: string) => void;
  openProfile: () => void;
  openNotifs: () => void;
}

export default function AcademicAdminOverview({ data, notifs, navigate, openProfile, openNotifs }: Props) {
  const profile = (data.profile || {}) as Record<string, unknown>;
  const inst = (data.institution || {}) as Record<string, unknown>;
  const kpis = (data.kpis || {}) as Record<string, unknown>;
  const courses = (Array.isArray(data.courses) ? data.courses : []) as Record<string, unknown>[];
  const subjects = (Array.isArray(data.subjects) ? data.subjects : []) as Record<string, unknown>[];
  const unassigned = (Array.isArray(data.unassigned_subjects) ? data.unassigned_subjects : []) as Record<string, unknown>[];
  const allocations = (Array.isArray(data.allocations) ? data.allocations : []) as Record<string, unknown>[];
  const timetable = (Array.isArray(data.timetable) ? data.timetable : []) as Record<string, unknown>[];
  const subjectTypes = (Array.isArray(data.subject_types) ? data.subject_types : []) as Record<string, unknown>[];
  const admissions = (Array.isArray(data.admissions) ? data.admissions : []) as Record<string, unknown>[];
  const departments = (Array.isArray(data.departments) ? data.departments : []) as Record<string, unknown>[];

  const totalSub = subjects.length || 1;
  const allocPct = ((subjects.length - unassigned.length) / totalSub) * 100;
  const totalStu = Number(kpis.enrolled_students ?? 0) + Number(kpis.pending_mappings ?? 0);
  const mapPct = totalStu ? (Number(kpis.enrolled_students ?? 0) / totalStu) * 100 : 100;
  const ttPct = Math.min(100, (timetable.length / totalSub) * 100);
  const maxType = Math.max(1, ...subjectTypes.map((t) => Number(t.count ?? 0)));

  return (
    <div className="stack" style={{ gap: 18 }}>
      <WelcomeBanner
        title={`Welcome back, ${String(profile.name || "Academic Administrator")}`}
        subtitle={`Academic Year: ${String(inst.academic_year || "2026-27")} · ${String(inst.semester || "Semester 5")} · Regulation: R23`}
        status={String(profile.status || "Active")}
        action={<button type="button" className="btn btn-primary btn-sm" onClick={openProfile}>View Profile</button>}
      />

      <section className="kpi-grid">
        <KpiCard label="Active Courses" value={String(kpis.courses ?? 0)} sub={`${String(kpis.branches ?? 0)} branches`} icon={<GraduationCap size={16} />} onClick={() => navigate("Course Management")} />
        <KpiCard label="Enrolled Students" value={String(kpis.enrolled_students ?? 0)} sub={`${String(kpis.pending_mappings ?? 0)} pending mapping`} icon={<Users size={16} />} onClick={() => navigate("Student Enrollment")} />
        <KpiCard label="Active Subjects" value={String(kpis.subjects ?? 0)} sub={`${unassigned.length} unassigned`} icon={<BookOpen size={16} />} badge={<StatusBadge value={unassigned.length > 0 ? "Pending" : "Active"} />} onClick={() => navigate("Subject Management")} />
        <KpiCard label="Assigned Faculty" value={String(kpis.assigned_faculty ?? 0)} sub={`${allocations.length} allocation(s)`} icon={<Users size={16} />} onClick={() => navigate("Faculty Subject Assignment")} />
        <KpiCard label="Pending Tasks" value={String(kpis.pending_tasks ?? 0)} sub="Config gaps" icon={<ClipboardList size={16} />} badge={<StatusBadge value={Number(kpis.pending_tasks ?? 0) > 0 ? "Pending" : "Completed"} />} onClick={() => navigate("Academic Requests")} />
      </section>

      <SectionCard title="Academic Readiness & Curriculum Distribution" action={<span className="badge">Live Data</span>}>
        <div className="grid-3" style={{ marginBottom: subjectTypes.length ? 16 : 0 }}>
          <DonutChart percent={mapPct} color="var(--color-success)" label="Student Mapping" sub={`${String(kpis.enrolled_students ?? 0)}/${totalStu} mapped`} />
          <DonutChart percent={allocPct} color="var(--color-primary)" label="Faculty Allocation" sub={`${subjects.length - unassigned.length}/${subjects.length} subjects`} />
          <DonutChart percent={ttPct} color="var(--color-accent)" label="Timetable Coverage" sub={`${timetable.length} scheduled slot(s)`} />
        </div>
        {subjectTypes.length > 0 && (
          <div className="stack" style={{ paddingTop: 14, borderTop: "1px solid var(--color-border)" }}>
            <strong style={{ fontSize: 13 }}>Subjects by Type</strong>
            {subjectTypes.map((st, i) => (
              <ProgressBarRow
                key={i}
                label={String(st.type)}
                valueLabel={`${Number(st.count ?? 0)} subject(s)`}
                percent={Math.round((Number(st.count ?? 0) / maxType) * 100)}
              />
            ))}
          </div>
        )}
      </SectionCard>

      <div className="grid-2">
        <SectionCard title={`Academic Structure (${courses.length})`} action={<button type="button" className="btn btn-sm" onClick={() => navigate("Course Management")}>Manage</button>}>
          <div className="stack">
            {courses.map((c, i) => (
              <div key={i} className="list-item">
                <div><div style={{ fontWeight: 600 }}>{String(c.course)} – {String(c.branch)}</div><div className="text-muted tabular" style={{ fontSize: 12.5 }}>Regulation: {String(c.regulation)} · {String(c.duration_years)} yrs</div></div>
                <StatusBadge value={c.status} />
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard title={`Allocation Gaps (${unassigned.length})`} action={<button type="button" className="btn btn-sm" onClick={() => navigate("Faculty Subject Assignment")}>Assign Faculty</button>}>
          {unassigned.length === 0 ? (
            <p className="text-muted" style={{ margin: 0 }}>All active subjects have faculty assigned.</p>
          ) : (
            <div className="stack">
              {unassigned.map((s, i) => (
                <div key={i} className="list-item">
                  <div><div style={{ fontWeight: 600 }}>{String(s.code)} — {String(s.name)}</div><div className="text-muted tabular" style={{ fontSize: 12.5 }}>Sem {String(s.semester)} · {String(s.type)}</div></div>
                  <StatusBadge value="Pending" />
                </div>
              ))}
            </div>
          )}
        </SectionCard>
      </div>

      <div className="grid-2">
        <SectionCard title="Departments & Pending Admissions" action={<span className="badge tabular">{departments.length} Depts</span>}>
          <div className="stack">
            {admissions.slice(0, 3).map((a, i) => (
              <div key={i} className="list-item">
                <div><div style={{ fontWeight: 600 }}>{String(a.applicant_name)}</div><div className="text-muted" style={{ fontSize: 12.5 }}>{String(a.course)} {String(a.branch)} · Fee: {String(a.fee_status)}</div></div>
                <StatusBadge value={a.status} />
              </div>
            ))}
            <div className="text-muted tabular" style={{ fontSize: 12.5 }}>
              Coordination counts — Transport: <strong>{String(data.transport_count ?? 0)}</strong> · Hostel: <strong>{String(data.hostel_count ?? 0)}</strong>
            </div>
          </div>
        </SectionCard>

        <SectionCard title={`Notifications (${notifs.length})`} action={<button type="button" className="btn btn-sm" onClick={openNotifs}><Bell size={13} /> View All</button>}>
          {notifs.length === 0 ? (
            <p className="text-muted" style={{ margin: 0 }}>No academic notifications yet.</p>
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
