"use client";

import React, { useMemo, useState } from "react";
import { Award, BookOpen, Eye, GraduationCap, Search } from "lucide-react";
import { KpiCard, Modal, ProgressBarRow, SectionCard, StatusBadge } from "@/components/ui/Primitives";
import { asArray, EmptyState, FacultyRecord, num, PageHeader, str } from "@/app/(dashboards)/faculty/components/FacultyShared";

export default function StudentAcademics({ data }: { data: FacultyRecord }) {
  const student = (data.student || {}) as FacultyRecord;
  const enrollment = (data.enrollment || {}) as FacultyRecord;
  const summary = (data.summary || {}) as FacultyRecord;
  const semesters = asArray(data.semesters);
  const subjects = asArray(data.subjects);

  const [selectedSem, setSelectedSem] = useState<string>("All");
  const [typeFilter, setTypeFilter] = useState<string>("All");
  const [query, setQuery] = useState("");
  const [detail, setDetail] = useState<FacultyRecord | null>(null);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return subjects.filter((s) => {
      if (selectedSem !== "All" && str(s.semester) !== selectedSem) return false;
      if (typeFilter !== "All" && str(s.type, "Theory") !== typeFilter) return false;
      if (!q) return true;
      return [s.code, s.name, s.faculty_name, s.type].some((v) => str(v, "").toLowerCase().includes(q));
    });
  }, [subjects, selectedSem, typeFilter, query]);

  const regCr = num(summary.registered_credits);
  const compCr = num(summary.completed_credits);
  const pct = regCr > 0 ? Math.min(100, Math.round((compCr / (compCr + regCr)) * 100)) : 0;

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Academics"
        subtitle={`${str(student.name)} (${str(student.roll_no)}) · ${str(enrollment.course)} – ${str(enrollment.branch)} · ${str(enrollment.regulation)} · Sec ${str(enrollment.section)}`}
        readOnly
      />

      <div className="kpi-grid">
        <KpiCard label="Current Semester" value={`Sem ${str(summary.current_semester ?? enrollment.semester)}`} sub={str(enrollment.academic_year)} icon={<GraduationCap size={16} />} />
        <KpiCard label="Enrolled Subjects" value={num(summary.enrolled_subjects, subjects.length)} sub="Current semester" icon={<BookOpen size={16} />} />
        <KpiCard label="Registered Credits" value={regCr} sub="Active curriculum" icon={<BookOpen size={16} />} />
        <KpiCard label="Credits Completed" value={compCr} sub={`${num(summary.completed_semesters)} sem(s) published`} icon={<Award size={16} />} />
      </div>

      {semesters.length > 0 && (
        <SectionCard title="Semester-wise Progression" subtitle="Select a semester to filter enrolled subjects">
          <div className="row" style={{ gap: 8, flexWrap: "wrap", marginBottom: 12 }}>
            <button type="button" className={`btn btn-sm ${selectedSem === "All" ? "btn-primary" : "btn-outline"}`} onClick={() => setSelectedSem("All")}>All Semesters</button>
            {semesters.map((sm) => (
              <button
                key={str(sm.semester)}
                type="button"
                className={`btn btn-sm ${selectedSem === str(sm.semester) ? "btn-primary" : "btn-outline"}`}
                onClick={() => setSelectedSem(str(sm.semester))}
              >
                Sem {str(sm.semester)} · {str(sm.status)}
              </button>
            ))}
          </div>
          <ProgressBarRow label="Published Credit Completion" valueLabel={`${compCr} completed · ${regCr} active`} percent={pct} color="var(--color-accent)" />
        </SectionCard>
      )}

      <SectionCard
        title={`Enrolled Subjects (${filtered.length})`}
        subtitle="Click any subject to inspect credits, assigned faculty, and classification"
        action={
          <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
            <div className="cms-search-box" style={{ display: "flex", width: 220 }}>
              <Search size={14} />
              <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search code, title, faculty..." />
            </div>
            <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
              <option value="All">All Types</option>
              <option>Theory</option>
              <option>Laboratory</option>
              <option>Elective</option>
              <option>Project</option>
            </select>
          </div>
        }
      >
        {filtered.length === 0 ? (
          <EmptyState title="No subjects found" description="Try clearing your search or semester filter." />
        ) : (
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(275px, 1fr))", gap: 14 }}>
            {filtered.map((s) => (
              <div key={str(s.code)} className="card" style={{ padding: 14, display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 10 }}>
                <div>
                  <div className="row" style={{ justifyContent: "space-between" }}>
                    <span className="pill info tabular">{str(s.code)}</span>
                    <StatusBadge value={s.enrollment_status || "Enrolled"} />
                  </div>
                  <h4 style={{ margin: "8px 0 4px", fontSize: 15, fontWeight: 700 }}>{str(s.name)}</h4>
                  <div className="text-muted" style={{ fontSize: 12.5 }}>
                    {str(s.type, "Theory")} · {num(s.credits)} credits · Sem {str(s.semester)}
                  </div>
                  <div className="text-muted" style={{ fontSize: 12, marginTop: 4 }}>Faculty: {str(s.faculty_name)}</div>
                </div>
                <button type="button" className="btn btn-sm btn-outline" onClick={() => setDetail(s)}>
                  <Eye size={12} /> View Details
                </button>
              </div>
            ))}
          </div>
        )}
      </SectionCard>

      <Modal open={Boolean(detail)} title={detail ? `${str(detail.code)} — ${str(detail.name)}` : "Subject Details"} onClose={() => setDetail(null)}>
        {detail && (
          <div className="kv-grid">
            <div><div className="kv-key">Subject Code</div><div className="kv-val tabular">{str(detail.code)}</div></div>
            <div><div className="kv-key">Type</div><div className="kv-val">{str(detail.type, "Theory")}</div></div>
            <div><div className="kv-key">Credits</div><div className="kv-val tabular">{num(detail.credits)}</div></div>
            <div><div className="kv-key">Semester</div><div className="kv-val">Semester {str(detail.semester)}</div></div>
            <div><div className="kv-key">Assigned Faculty</div><div className="kv-val">{str(detail.faculty_name)}</div></div>
            <div><div className="kv-key">Department</div><div className="kv-val">{str(detail.department_id)}</div></div>
          </div>
        )}
      </Modal>
    </div>
  );
}
