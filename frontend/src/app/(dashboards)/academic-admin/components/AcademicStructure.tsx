"use client";

import React, { useMemo, useState } from "react";
import { BookOpen, Building2, Calendar, GraduationCap, Plus, Search } from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { KpiCard, Modal, SectionCard, StatusBadge } from "@/components/ui/Primitives";
import {
  asArray,
  EmptyState,
  FacultyRecord,
  InlineFeedback,
  num,
  PageHeader,
  PendingApiBanner,
  str,
} from "@/app/(dashboards)/faculty/components/FacultyShared";

/* ─── 2. Academic Year Management ───────────────────────────────────────── */
export function AcademicYearView({ data }: { data: FacultyRecord }) {
  const years = asArray(data.academic_years);
  const inst = (data.institution || {}) as FacultyRecord;
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [start, setStart] = useState("2027-07-01");
  const [end, setEnd] = useState("2028-05-31");
  const [notice, setNotice] = useState("");

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Academic Year Management"
        subtitle="Institutional academic cycles, start/end dates, and active session status"
        badge="API Pending (Write)"
        action={<button type="button" className="btn btn-sm btn-primary" onClick={() => setOpen(true)}><Plus size={13} /> New Academic Year</button>}
      />
      <PendingApiBanner endpoints={["POST /api/academic-admin/academic-years", "PATCH /api/academic-admin/academic-years/{id}"]} note="Academic years load read-only from GET /api/academic-admin/dashboard." />
      <InlineFeedback success={notice} onClearSuccess={() => setNotice("")} />

      <div className="kpi-grid">
        <KpiCard label="Current Active Year" value={str(inst.academic_year, "2026-27")} sub="Institutional default" icon={<Calendar size={16} />} />
        <KpiCard label="Configured Years" value={years.length} sub="Total records" icon={<Calendar size={16} />} />
      </div>

      <SectionCard title={`Academic Years (${years.length})`}>
        {years.length === 0 ? (
          <EmptyState title="No academic year records" description={`Active institution year is ${str(inst.academic_year, "2026-27")}.`} />
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID / Code</th><th>Academic Year</th><th>Start</th><th>End</th><th>Status</th></tr></thead>
              <tbody>
                {years.map((y, i) => (
                  <tr key={str(y.id, String(i))}>
                    <td className="tabular">{str(y.id || y.code)}</td>
                    <td><strong>{str(y.name || y.year || y.label)}</strong></td>
                    <td className="tabular">{str(y.start_date)}</td>
                    <td className="tabular">{str(y.end_date)}</td>
                    <td><StatusBadge value={y.status || "Active"} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <Modal open={open} title="Create Academic Year (Preview)" onClose={() => setOpen(false)}>
        <form onSubmit={(e) => { e.preventDefault(); setOpen(false); setNotice("Validated in preview only — NOT persisted to backend."); }} className="stack" style={{ gap: 12 }}>
          <div className="field"><label htmlFor="ay-name">Academic Year</label><input id="ay-name" value={name} onChange={(e) => setName(e.target.value)} required placeholder="2027-28" /></div>
          <div className="grid-2">
            <div className="field"><label htmlFor="ay-s">Start Date</label><input id="ay-s" type="date" value={start} onChange={(e) => setStart(e.target.value)} required /></div>
            <div className="field"><label htmlFor="ay-e">End Date</label><input id="ay-e" type="date" value={end} onChange={(e) => setEnd(e.target.value)} required /></div>
          </div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary">Validate Preview</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

/* ─── 3 & 4. Course & Branch Management (LIVE: POST /api/academic-admin/courses) ─ */
export function CourseBranchView({
  data,
  onUpdated,
  isBranch,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
  isBranch?: boolean;
}) {
  const courses = asArray(data.courses);
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [course, setCourse] = useState("B.Tech");
  const [branch, setBranch] = useState("");
  const [regulation, setRegulation] = useState("R23");
  const [duration, setDuration] = useState("4");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return courses;
    return courses.filter((c) => [c.course, c.branch, c.regulation, c.id].some((v) => str(v, "").toLowerCase().includes(q)));
  }, [courses, query]);

  const uniqueCourses = Array.from(new Set(courses.map((c) => str(c.course))));

  async function handleAdd(e: React.FormEvent) {
    e.preventDefault();
    if (!course.trim() || !branch.trim() || !regulation.trim()) {
      setErr("Course, branch, and regulation are required.");
      return;
    }
    const exists = courses.some((c) => str(c.course).toLowerCase() === course.trim().toLowerCase() && str(c.branch).toLowerCase() === branch.trim().toLowerCase());
    if (exists) {
      setErr(`${course.trim()} — ${branch.trim()} already exists.`);
      return;
    }
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>("/api/academic-admin/courses", {
        method: "POST",
        body: JSON.stringify({
          course: course.trim(),
          branch: branch.trim(),
          regulation: regulation.trim(),
          duration_years: Math.max(1, num(duration, 4)),
        }),
      });
      if (res.ok === false || res.error) setErr(str(res.error, "Failed to add course/branch."));
      else {
        setOpen(false);
        setBranch("");
        const msg = `Added ${course.trim()} (${branch.trim()}, ${regulation.trim()}).`;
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
        title={isBranch ? "Branch Management" : "Course Management"}
        subtitle="Manage institutional programs, branches, durations, and applicable regulations"
        action={<button type="button" className="btn btn-sm btn-primary" onClick={() => setOpen(true)}><Plus size={13} /> Add Course / Branch</button>}
      />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />

      <div className="kpi-grid">
        <KpiCard label="Unique Courses" value={uniqueCourses.length} sub="Programs offered" icon={<GraduationCap size={16} />} />
        <KpiCard label="Total Branches" value={courses.length} sub="Active combinations" icon={<BookOpen size={16} />} />
      </div>

      <SectionCard
        title={`${isBranch ? "Branches" : "Courses & Branches"} (${filtered.length})`}
        action={
          <div className="cms-search-box" style={{ display: "flex", width: 220 }}>
            <Search size={14} />
            <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search course/branch..." />
          </div>
        }
      >
        {filtered.length === 0 ? <EmptyState title="No matching records" description="Add a course/branch or clear your search." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Course</th><th>Branch</th><th>Regulation</th><th>Duration</th><th>Status</th></tr></thead>
              <tbody>
                {filtered.map((c) => (
                  <tr key={str(c.id)}>
                    <td className="tabular">{str(c.id)}</td>
                    <td><strong>{str(c.course)}</strong></td>
                    <td>{str(c.branch)}</td>
                    <td><span className="pill info">{str(c.regulation)}</span></td>
                    <td className="tabular">{num(c.duration_years, 4)} yrs</td>
                    <td><StatusBadge value={c.status || "Active"} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <Modal open={open} title="Add Course / Branch" onClose={() => setOpen(false)}>
        <form onSubmit={handleAdd} className="stack" style={{ gap: 12 }}>
          <div className="grid-2">
            <div className="field"><label htmlFor="cb-course">Course</label><input id="cb-course" value={course} onChange={(e) => setCourse(e.target.value)} required placeholder="B.Tech / M.Tech / MBA" /></div>
            <div className="field"><label htmlFor="cb-branch">Branch</label><input id="cb-branch" value={branch} onChange={(e) => setBranch(e.target.value)} required placeholder="AI & ML" /></div>
          </div>
          <div className="grid-2">
            <div className="field"><label htmlFor="cb-reg">Regulation</label><input id="cb-reg" value={regulation} onChange={(e) => setRegulation(e.target.value)} required placeholder="R23" /></div>
            <div className="field"><label htmlFor="cb-dur">Duration (Years)</label><input id="cb-dur" type="number" min={1} max={6} value={duration} onChange={(e) => setDuration(e.target.value)} required /></div>
          </div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving..." : "Add Course / Branch"}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

/* ─── 5. Regulation Management ──────────────────────────────────────────── */
export function RegulationManagementView({ data }: { data: FacultyRecord }) {
  const regulations = asArray(data.regulations);
  const regConfig = (data.regulation_config || {}) as FacultyRecord;

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Regulation Management" subtitle="Versioned academic regulations and credit/passing rules" badge="API Pending (Write)" />
      <PendingApiBanner endpoints={["POST /api/academic-admin/regulations", "PATCH /api/academic-admin/regulations/{id}"]} note="Regulations load read-only from GET /api/academic-admin/dashboard." />
      <SectionCard title={`Regulations (${regulations.length})`}>
        {regulations.length === 0 ? (
          <div className="kv-grid">
            {Object.entries(regConfig).length === 0 ? <p className="text-muted">No regulation config records returned.</p> : Object.entries(regConfig).map(([k, v]) => (
              <div key={k}><div className="kv-key">{k}</div><div className="kv-val">{typeof v === "object" ? JSON.stringify(v) : str(v)}</div></div>
            ))}
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Code</th><th>Name</th><th>Effective Year</th><th>Total Credits</th><th>Status</th></tr></thead>
              <tbody>
                {regulations.map((r, i) => (
                  <tr key={str(r.id || r.code, String(i))}>
                    <td className="tabular"><strong>{str(r.code || r.id)}</strong></td>
                    <td>{str(r.name)}</td>
                    <td className="tabular">{str(r.effective_year)}</td>
                    <td className="tabular">{str(r.total_credits)}</td>
                    <td><StatusBadge value={r.status || "Active"} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>
    </div>
  );
}

/* ─── 6. Semester Management ────────────────────────────────────────────── */
export function SemesterManagementView({ data }: { data: FacultyRecord }) {
  const subjects = asArray(data.subjects);
  const semesters = useMemo(() => {
    const map = new Map<number, FacultyRecord[]>();
    subjects.forEach((s) => {
      const sem = num(s.semester, 1);
      map.set(sem, [...(map.get(sem) || []), s]);
    });
    return Array.from(map.entries()).sort((a, b) => a[0] - b[0]);
  }, [subjects]);

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Semester Management" subtitle="Configured semesters and mapped subject counts" badge="API Pending (Write)" />
      <PendingApiBanner endpoints={["POST /api/academic-admin/semesters", "PATCH /api/academic-admin/semesters/{id}"]} note="Semester structure is derived live from mapped subjects." />
      {semesters.length === 0 ? <SectionCard title="Semesters"><EmptyState title="No semester data" description="Add subjects to populate semester mappings." /></SectionCard> : (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(280px, 1fr))", gap: 14 }}>
          {semesters.map(([sem, subs]) => {
            const credits = subs.reduce((sum, s) => sum + num(s.credits), 0);
            return (
              <SectionCard key={sem} title={`Semester ${sem}`} subtitle={`${subs.length} subject(s) · ${credits} credits`}>
                <div className="stack" style={{ gap: 6 }}>
                  {subs.map((s) => (
                    <div key={str(s.code)} className="list-item" style={{ padding: "6px 10px", fontSize: 12.5 }}>
                      <span><strong>{str(s.code)}</strong> · {str(s.name)}</span>
                      <span className="pill info">{num(s.credits)} cr</span>
                    </div>
                  ))}
                </div>
              </SectionCard>
            );
          })}
        </div>
      )}
    </div>
  );
}

/* ─── 10. Department Academic Mapping ───────────────────────────────────── */
export function DepartmentMappingView({ data }: { data: FacultyRecord }) {
  const departments = asArray(data.departments);
  const subjects = asArray(data.subjects);

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Department Academic Mapping" subtitle="Live department directory and owned subject counts" readOnly />
      <SectionCard title={`Departments (${departments.length})`}>
        {departments.length === 0 ? <EmptyState title="No departments" description="Departments configured by Super Admin will appear here." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Department ID</th><th>Name</th><th>Code</th><th>Category</th><th>Owned Subjects</th></tr></thead>
              <tbody>
                {departments.map((d) => {
                  const id = str(d.id);
                  const count = subjects.filter((s) => str(s.department_id) === id).length;
                  return (
                    <tr key={id}>
                      <td className="tabular"><strong>{id}</strong></td>
                      <td>{str(d.name)}</td>
                      <td className="tabular">{str(d.code)}</td>
                      <td><span className="pill info"><Building2 size={11} style={{ marginRight: 4 }} />{str(d.category, "Academic")}</span></td>
                      <td className="tabular">{count}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>
    </div>
  );
}
