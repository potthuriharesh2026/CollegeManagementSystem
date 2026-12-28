"use client";

import React, { useMemo, useState } from "react";
import { BookOpen, Plus, Search } from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { KpiCard, Modal, ProgressBarRow, SectionCard, StatusBadge } from "@/components/ui/Primitives";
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

/* ─── 7. Subject Management (LIVE with department_id selector fix!) ─────── */
export function SubjectManagementView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const subjects = asArray(data.subjects);
  const departments = asArray(data.departments);

  const [query, setQuery] = useState("");
  const [typeFilter, setTypeFilter] = useState("All");
  const [open, setOpen] = useState(false);

  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [credits, setCredits] = useState("3");
  const [type, setType] = useState("Theory");
  const [semester, setSemester] = useState("5");
  const [departmentId, setDepartmentId] = useState(str(departments[0]?.id, "DEPT-CSE"));
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return subjects.filter((s) => {
      if (typeFilter !== "All" && str(s.type) !== typeFilter) return false;
      if (!q) return true;
      return [s.code, s.name, s.department_id, s.type].some((v) => str(v, "").toLowerCase().includes(q));
    });
  }, [subjects, query, typeFilter]);

  async function handleAdd(e: React.FormEvent) {
    e.preventDefault();
    if (!code.trim() || !name.trim() || !departmentId) {
      setErr("Subject code, name, and department are required.");
      return;
    }
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>("/api/academic-admin/subjects", {
        method: "POST",
        body: JSON.stringify({
          code: code.trim().toUpperCase(),
          name: name.trim(),
          credits: Math.max(1, num(credits, 3)),
          type,
          semester: Math.max(1, num(semester, 5)),
          department_id: departmentId,
        }),
      });
      if (res.ok === false || res.error) setErr(str(res.error, "Failed to add subject."));
      else {
        setOpen(false);
        setCode("");
        setName("");
        const msg = `Added subject ${code.trim().toUpperCase()} (${departmentId}).`;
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
        title="Subject Management"
        subtitle="Master subject catalogue with explicit department ownership selection"
        action={<button type="button" className="btn btn-sm btn-primary" onClick={() => setOpen(true)}><Plus size={13} /> Add Subject</button>}
      />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />

      <SectionCard
        title={`Subjects (${filtered.length})`}
        action={
          <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
            <div className="cms-search-box" style={{ display: "flex", width: 220 }}>
              <Search size={14} />
              <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search code, name, dept..." />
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
        {filtered.length === 0 ? <EmptyState title="No subjects found" description="Add a subject or clear filters." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Code</th><th>Subject Name</th><th>Department</th><th>Type</th><th>Semester</th><th>Credits</th></tr></thead>
              <tbody>
                {filtered.map((s) => (
                  <tr key={str(s.id || s.code)}>
                    <td className="tabular"><strong>{str(s.code)}</strong></td>
                    <td>{str(s.name)}</td>
                    <td className="tabular">{str(s.department_id)}</td>
                    <td><span className="pill info">{str(s.type, "Theory")}</span></td>
                    <td className="tabular">Sem {str(s.semester)}</td>
                    <td className="tabular">{num(s.credits)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <Modal open={open} title="Add Subject" onClose={() => setOpen(false)}>
        <form onSubmit={handleAdd} className="stack" style={{ gap: 12 }}>
          <div className="grid-2">
            <div className="field"><label htmlFor="sub-code">Subject Code</label><input id="sub-code" value={code} onChange={(e) => setCode(e.target.value)} required placeholder="CS601" /></div>
            <div className="field"><label htmlFor="sub-dept">Department</label>
              <select id="sub-dept" value={departmentId} onChange={(e) => setDepartmentId(e.target.value)} required>
                {departments.length === 0 ? <option value="DEPT-CSE">DEPT-CSE</option> : departments.map((d) => (
                  <option key={str(d.id)} value={str(d.id)}>{str(d.name)} ({str(d.id)})</option>
                ))}
              </select>
            </div>
          </div>
          <div className="field"><label htmlFor="sub-name">Subject Name</label><input id="sub-name" value={name} onChange={(e) => setName(e.target.value)} required placeholder="Compiler Design" /></div>
          <div className="grid-3">
            <div className="field"><label htmlFor="sub-type">Type</label>
              <select id="sub-type" value={type} onChange={(e) => setType(e.target.value)}>
                <option>Theory</option><option>Laboratory</option><option>Elective</option><option>Project</option>
              </select>
            </div>
            <div className="field"><label htmlFor="sub-sem">Semester</label><input id="sub-sem" type="number" min={1} max={10} value={semester} onChange={(e) => setSemester(e.target.value)} required /></div>
            <div className="field"><label htmlFor="sub-cr">Credits</label><input id="sub-cr" type="number" min={1} max={12} value={credits} onChange={(e) => setCredits(e.target.value)} required /></div>
          </div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving..." : "Add Subject"}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

/* ─── 8. Curriculum Management ──────────────────────────────────────────── */
export function CurriculumManagementView({ data }: { data: FacultyRecord }) {
  const subjects = asArray(data.subjects);
  const courses = asArray(data.courses);
  const [courseFilter, setCourseFilter] = useState("All");

  const semGroups = useMemo(() => {
    const map = new Map<number, FacultyRecord[]>();
    subjects.forEach((s) => {
      const sem = num(s.semester, 1);
      map.set(sem, [...(map.get(sem) || []), s]);
    });
    return Array.from(map.entries()).sort((a, b) => a[0] - b[0]);
  }, [subjects]);

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Curriculum Management" subtitle="Hierarchical semester-wise curriculum structure" badge="API Pending (Versioning)" />
      <PendingApiBanner endpoints={["POST /api/academic-admin/curriculum", "PATCH /api/academic-admin/curriculum/{id}"]} note="Displays live subjects grouped by semester; curriculum versioning awaits backend support." />
      <div className="row" style={{ gap: 8 }}>
        <select value={courseFilter} onChange={(e) => setCourseFilter(e.target.value)}>
          <option value="All">All Courses ({courses.length})</option>
          {courses.map((c) => <option key={str(c.id)} value={str(c.id)}>{str(c.course)} — {str(c.branch)} ({str(c.regulation)})</option>)}
        </select>
      </div>
      {semGroups.length === 0 ? <SectionCard title="Curriculum"><EmptyState title="No curriculum items" description="Add subjects to build the semester curriculum." /></SectionCard> : semGroups.map(([sem, subs]) => (
        <SectionCard key={sem} title={`Semester ${sem}`} subtitle={`${subs.length} subject(s) · ${subs.reduce((sum, s) => sum + num(s.credits), 0)} credits`}>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Code</th><th>Subject</th><th>Type</th><th>Department</th><th>Credits</th></tr></thead>
              <tbody>
                {subs.map((s) => (
                  <tr key={str(s.code)}>
                    <td className="tabular"><strong>{str(s.code)}</strong></td>
                    <td>{str(s.name)}</td>
                    <td><span className="pill info">{str(s.type, "Theory")}</span></td>
                    <td>{str(s.department_id)}</td>
                    <td className="tabular">{num(s.credits)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>
      ))}
    </div>
  );
}

/* ─── 9. Credit Structure ───────────────────────────────────────────────── */
export function CreditStructureView({ data }: { data: FacultyRecord }) {
  const subjects = asArray(data.subjects);
  const typeTotals = useMemo(() => {
    const map = new Map<string, number>();
    subjects.forEach((s) => {
      const t = str(s.type, "Theory");
      map.set(t, (map.get(t) || 0) + num(s.credits));
    });
    return Array.from(map.entries());
  }, [subjects]);
  const totalCredits = subjects.reduce((sum, s) => sum + num(s.credits), 0);

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Credit Structure" subtitle="Live credit distribution by subject type (Theory, Lab, Elective, Project)" readOnly />
      <div className="kpi-grid">
        <KpiCard label="Total Credits" value={totalCredits} sub={`Across ${subjects.length} subjects`} icon={<BookOpen size={16} />} />
        {typeTotals.map(([t, c]) => (
          <KpiCard key={t} label={`${t} Credits`} value={c} sub={totalCredits ? `${Math.round((c / totalCredits) * 100)}% of total` : "—"} />
        ))}
      </div>
      <SectionCard title="Credit Distribution Breakdown">
        <div className="stack" style={{ gap: 12 }}>
          {typeTotals.map(([t, c]) => (
            <ProgressBarRow
              key={t}
              label={t}
              valueLabel={`${c} credits`}
              percent={totalCredits ? (c / totalCredits) * 100 : 0}
              color="var(--color-primary)"
            />
          ))}
        </div>
      </SectionCard>
    </div>
  );
}

/* ─── 16. Elective Management ───────────────────────────────────────────── */
export function ElectiveManagementView({ data }: { data: FacultyRecord }) {
  const electives = asArray(data.electives);
  const electiveSubjects = asArray(data.subjects).filter((s) => str(s.type).toLowerCase().includes("elect"));

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Elective Management" subtitle="Elective groups, eligible subjects, and student selection windows" badge="API Pending (Write)" />
      <PendingApiBanner endpoints={["POST /api/academic-admin/electives", "POST /api/academic-admin/electives/{id}/allocate"]} note="Configured electives load read-only from GET /api/academic-admin/dashboard." />
      <SectionCard title={`Elective Groups (${electives.length})`}>
        {electives.length === 0 ? <EmptyState title="No elective groups configured" description="Use elective subjects listed below once elective group CRUD APIs are available." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Group</th><th>Semester</th><th>Capacity</th><th>Status</th></tr></thead>
              <tbody>
                {electives.map((el, i) => (
                  <tr key={str(el.id, String(i))}>
                    <td className="tabular">{str(el.id)}</td>
                    <td><strong>{str(el.name || el.title)}</strong></td>
                    <td className="tabular">Sem {str(el.semester)}</td>
                    <td className="tabular">{str(el.capacity)}</td>
                    <td><StatusBadge value={el.status || "Active"} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>
      <SectionCard title={`Elective-Type Subjects (${electiveSubjects.length})`}>
        {electiveSubjects.length === 0 ? <EmptyState title="No elective subjects added" description="Create a subject with type 'Elective' in Subject Management." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Code</th><th>Name</th><th>Semester</th><th>Credits</th></tr></thead>
              <tbody>
                {electiveSubjects.map((s) => (
                  <tr key={str(s.code)}><td className="tabular">{str(s.code)}</td><td>{str(s.name)}</td><td className="tabular">Sem {str(s.semester)}</td><td className="tabular">{num(s.credits)}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>
    </div>
  );
}
