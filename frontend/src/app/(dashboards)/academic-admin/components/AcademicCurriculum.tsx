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
export function CurriculumManagementView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const subjects = asArray(data.subjects);
  const courses = asArray(data.courses);
  const curriculum = asArray(data.curriculum);
  const [courseFilter, setCourseFilter] = useState("All");
  const [open, setOpen] = useState(false);
  const [subjectCode, setSubjectCode] = useState(str(subjects[0]?.code, ""));
  const [semester, setSemester] = useState("1");
  const [isMandatory, setIsMandatory] = useState(true);
  const [electiveGroup, setElectiveGroup] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  const semGroups = useMemo(() => {
    const map = new Map<number, FacultyRecord[]>();
    subjects.forEach((s) => {
      const sem = num(s.semester, 1);
      map.set(sem, [...(map.get(sem) || []), s]);
    });
    return Array.from(map.entries()).sort((a, b) => a[0] - b[0]);
  }, [subjects]);

  async function handleMap(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      await boltFetch("/api/academic-admin/curriculum", {
        method: "POST",
        body: JSON.stringify({
          subject_code: subjectCode,
          semester: Number(semester),
          is_mandatory: isMandatory,
          elective_group: electiveGroup.trim() || undefined,
        }),
      });
      setOpen(false);
      setElectiveGroup("");
      setOk("Curriculum course mapped.");
      onUpdated("Curriculum course mapped.");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Failed to map curriculum course.");
    } finally {
      setBusy(false);
    }
  }

  async function toggleMandatory(c: FacultyRecord) {
    setBusy(true);
    setErr("");
    try {
      await boltFetch(`/api/academic-admin/curriculum/${str(c.id)}`, {
        method: "PATCH",
        body: JSON.stringify({ is_mandatory: !c.is_mandatory }),
      });
      setOk(`Curriculum item ${str(c.subject_code)} updated.`);
      onUpdated(`Updated mandatory flag for ${str(c.subject_code)}.`);
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Failed to update curriculum item.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Curriculum Management"
        subtitle="Hierarchical semester-wise curriculum structure"
        action={<button type="button" className="btn btn-sm btn-primary" onClick={() => setOpen(true)}><Plus size={13} /> Map Course</button>}
      />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />
      <div className="row" style={{ gap: 8 }}>
        <select value={courseFilter} onChange={(e) => setCourseFilter(e.target.value)}>
          <option value="All">All Courses ({courses.length})</option>
          {courses.map((c) => <option key={str(c.id)} value={str(c.id)}>{str(c.course)} — {str(c.branch)} ({str(c.regulation)})</option>)}
        </select>
      </div>

      <SectionCard title={`Mapped Curriculum Entries (${curriculum.length})`}>
        {curriculum.length === 0 ? (
          <EmptyState title="No explicit curriculum entries" description="Map subjects into semesters and elective pools using Map Course." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Subject</th><th>Name</th><th>Semester</th><th>Mandatory</th><th>Elective Group</th><th>Action</th></tr></thead>
              <tbody>
                {curriculum.map((c, i) => (
                  <tr key={str(c.id, String(i))}>
                    <td className="tabular"><strong>{str(c.subject_code)}</strong></td>
                    <td>{str(c.subject_name)}</td>
                    <td className="tabular">Sem {num(c.semester)}</td>
                    <td><StatusBadge value={c.is_mandatory ? "Mandatory" : "Elective"} /></td>
                    <td>{str(c.elective_group, "—")}</td>
                    <td>
                      {c.id ? (
                        <button type="button" className="btn btn-sm" disabled={busy} onClick={() => toggleMandatory(c)}>
                          Toggle Mandatory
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

      <Modal open={open} title="Map Course to Curriculum" onClose={() => setOpen(false)}>
        <form onSubmit={handleMap} className="stack" style={{ gap: 12 }}>
          <div className="field">
            <label htmlFor="cur-sub">Subject</label>
            <select id="cur-sub" value={subjectCode} onChange={(e) => setSubjectCode(e.target.value)} required>
              {subjects.map((s) => <option key={str(s.code)} value={str(s.code)}>{str(s.code)} — {str(s.name)}</option>)}
            </select>
          </div>
          <div className="grid-2">
            <div className="field"><label htmlFor="cur-sem">Semester</label><input id="cur-sem" type="number" min={1} max={10} value={semester} onChange={(e) => setSemester(e.target.value)} required /></div>
            <div className="field"><label htmlFor="cur-eg">Elective Group (optional)</label><input id="cur-eg" value={electiveGroup} onChange={(e) => setElectiveGroup(e.target.value)} placeholder="PE-I" /></div>
          </div>
          <label className="row" style={{ gap: 8, fontSize: 13 }}>
            <input type="checkbox" checked={isMandatory} onChange={(e) => setIsMandatory(e.target.checked)} />
            Mandatory course
          </label>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Save Mapping"}</button>
          </div>
        </form>
      </Modal>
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
export function ElectiveManagementView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const electives = asArray(data.electives);
  const subjects = asArray(data.subjects);
  const electiveSubjects = subjects.filter((s) => str(s.type).toLowerCase().includes("elect"));
  const [openCreate, setOpenCreate] = useState(false);
  const [allocGroupId, setAllocGroupId] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [semester, setSemester] = useState("5");
  const [minCourses, setMinCourses] = useState("1");
  const [maxCourses, setMaxCourses] = useState("2");
  const [subjectCode, setSubjectCode] = useState(str(electiveSubjects[0]?.code || subjects[0]?.code, ""));
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      await boltFetch("/api/academic-admin/electives", {
        method: "POST",
        body: JSON.stringify({
          name: name.trim(),
          semester: Number(semester),
          min_courses: Number(minCourses),
          max_courses: Number(maxCourses),
        }),
      });
      setOpenCreate(false);
      setName("");
      setOk("Elective group created.");
      onUpdated("Elective group created.");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Failed to create elective group.");
    } finally {
      setBusy(false);
    }
  }

  async function handleAllocate(e: React.FormEvent) {
    e.preventDefault();
    if (!allocGroupId) return;
    setBusy(true);
    setErr("");
    try {
      await boltFetch(`/api/academic-admin/electives/${allocGroupId}/allocate`, {
        method: "POST",
        body: JSON.stringify({ subject_code: subjectCode }),
      });
      setAllocGroupId(null);
      setOk(`Allocated ${subjectCode} to elective group.`);
      onUpdated(`Allocated ${subjectCode} to elective group.`);
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Failed to allocate elective subject.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Elective Management"
        subtitle="Elective groups, eligible subjects, and student selection windows"
        action={<button type="button" className="btn btn-sm btn-primary" onClick={() => setOpenCreate(true)}><Plus size={13} /> New Elective Group</button>}
      />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />
      <SectionCard title={`Elective Groups (${electives.length})`}>
        {electives.length === 0 ? <EmptyState title="No elective groups configured" description="Create an elective group and allocate elective subjects to it." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Group</th><th>Semester</th><th>Min / Max</th><th>Status</th><th>Action</th></tr></thead>
              <tbody>
                {electives.map((el, i) => (
                  <tr key={str(el.id, String(i))}>
                    <td><strong>{str(el.name || el.title)}</strong></td>
                    <td className="tabular">Sem {str(el.semester)}</td>
                    <td className="tabular">{num(el.min_courses, 1)} / {num(el.max_courses || el.capacity, 1)}</td>
                    <td><StatusBadge value={el.status || "Active"} /></td>
                    <td>
                      {el.id ? (
                        <button type="button" className="btn btn-sm" onClick={() => setAllocGroupId(str(el.id))}>
                          Allocate Subject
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

      <Modal open={openCreate} title="Create Elective Group" onClose={() => setOpenCreate(false)}>
        <form onSubmit={handleCreate} className="stack" style={{ gap: 12 }}>
          <div className="field"><label htmlFor="eg-name">Group Name</label><input id="eg-name" value={name} onChange={(e) => setName(e.target.value)} required placeholder="Professional Elective I" /></div>
          <div className="grid-3">
            <div className="field"><label htmlFor="eg-sem">Semester</label><input id="eg-sem" type="number" min={1} max={10} value={semester} onChange={(e) => setSemester(e.target.value)} required /></div>
            <div className="field"><label htmlFor="eg-min">Min Courses</label><input id="eg-min" type="number" min={1} value={minCourses} onChange={(e) => setMinCourses(e.target.value)} required /></div>
            <div className="field"><label htmlFor="eg-max">Max Courses</label><input id="eg-max" type="number" min={1} value={maxCourses} onChange={(e) => setMaxCourses(e.target.value)} required /></div>
          </div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setOpenCreate(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Create Group"}</button>
          </div>
        </form>
      </Modal>

      <Modal open={Boolean(allocGroupId)} title="Allocate Subject to Elective Group" onClose={() => setAllocGroupId(null)}>
        <form onSubmit={handleAllocate} className="stack" style={{ gap: 12 }}>
          <div className="field">
            <label htmlFor="eg-sub">Subject</label>
            <select id="eg-sub" value={subjectCode} onChange={(e) => setSubjectCode(e.target.value)} required>
              {subjects.map((s) => <option key={str(s.code)} value={str(s.code)}>{str(s.code)} — {str(s.name)}</option>)}
            </select>
          </div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setAllocGroupId(null)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Allocating…" : "Allocate Subject"}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
