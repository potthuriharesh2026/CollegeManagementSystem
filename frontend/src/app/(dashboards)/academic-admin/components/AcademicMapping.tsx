"use client";

import React, { useEffect, useMemo, useState } from "react";
import { AlertTriangle, Layers, Plus, Upload, Users } from "lucide-react";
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

/* ─── 11. Student Enrollment ────────────────────────────────────────────── */
export function StudentEnrollmentView({ data }: { data: FacultyRecord }) {
  const admissions = asArray(data.admissions);
  const kpis = (data.kpis || {}) as FacultyRecord;
  const [csvInfo, setCsvInfo] = useState("");

  function handleCsvPreview(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setCsvInfo(`Selected "${file.name}" (${Math.round(file.size / 1024)} KB) for validation preview only. Backend bulk-import endpoint is pending.`);
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Student Enrollment"
        subtitle="Program enrollment, pending admissions mapping, and bulk CSV/Excel preview"
        badge="API Pending (Write)"
        action={
          <label className="btn btn-sm btn-outline" style={{ cursor: "pointer" }}>
            <Upload size={13} /> Preview Bulk CSV
            <input type="file" accept=".csv,.xlsx" hidden onChange={handleCsvPreview} />
          </label>
        }
      />
      <PendingApiBanner endpoints={["POST /api/academic-admin/enrollments", "POST /api/academic-admin/enrollments/bulk-import"]} note="Admissions records load live from GET /api/academic-admin/dashboard." />
      <InlineFeedback success={csvInfo} onClearSuccess={() => setCsvInfo("")} />

      <div className="kpi-grid">
        <KpiCard label="Enrolled Students" value={num(kpis.enrolled_students)} sub="Active institutional count" icon={<Users size={16} />} />
        <KpiCard label="Admissions Records" value={admissions.length} sub="Total entries" icon={<Users size={16} />} />
        <KpiCard label="Pending Mapping" value={num(kpis.pending_mappings)} sub="Awaiting confirmation" icon={<AlertTriangle size={16} />} tone={num(kpis.pending_mappings) > 0 ? "danger" : "success"} />
      </div>

      <SectionCard title={`Enrollment & Admissions (${admissions.length})`}>
        {admissions.length === 0 ? <EmptyState title="No admission records" description="Pending and confirmed student admissions appear here." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Applicant / Student</th><th>Course / Branch</th><th>Status</th></tr></thead>
              <tbody>
                {admissions.map((a) => (
                  <tr key={str(a.id)}>
                    <td className="tabular">{str(a.id)}</td>
                    <td><strong>{str(a.name || a.student_name || a.student_id)}</strong></td>
                    <td>{str(a.course)} {str(a.branch, "")}</td>
                    <td><StatusBadge value={a.status || "Pending"} /></td>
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

/* ─── 12. Student Academic Mapping ──────────────────────────────────────── */
export function StudentAcademicMappingView({ data }: { data: FacultyRecord }) {
  const admissions = asArray(data.admissions);
  const batches = asArray(data.batches);
  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Student Academic Mapping" subtitle="Course, branch, regulation, semester, section, and batch placement" badge="API Pending (Write)" />
      <PendingApiBanner endpoints={["PATCH /api/academic-admin/students/{id}/mapping"]} note="Shows live admission mapping statuses; editing official student placement awaits the mapping API." />
      <div className="kpi-grid">
        <KpiCard label="Pending Mappings" value={admissions.filter((a) => str(a.status) !== "Confirmed").length} sub="Require verification" icon={<AlertTriangle size={16} />} />
        <KpiCard label="Active Batches" value={batches.length} sub="Available for assignment" icon={<Layers size={16} />} />
      </div>
      <SectionCard title={`Mapping Queue (${admissions.length})`}>
        {admissions.length === 0 ? <EmptyState title="No mapping records" description="Student records awaiting mapping appear here." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Student</th><th>Course / Branch</th><th>Academic Status</th></tr></thead>
              <tbody>
                {admissions.map((a) => (
                  <tr key={str(a.id)}>
                    <td className="tabular">{str(a.id)}</td>
                    <td>{str(a.name || a.student_name || a.student_id)}</td>
                    <td>{str(a.course)} · {str(a.branch)}</td>
                    <td><StatusBadge value={a.status || "Pending"} /></td>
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

/* ─── 13. Faculty Subject Assignment (LIVE with Faculty Dropdown Fix!) ──── */
export function FacultyAllocationView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const subjects = asArray(data.subjects);
  const unassigned = asArray(data.unassigned_subjects);
  const allocations = asArray(data.allocations);
  const timetable = asArray(data.timetable);

  // Build real faculty ID options from live allocations/subjects (zero invented IDs)
  const facultyOptions = useMemo(() => {
    const ids = new Set<string>();
    allocations.forEach((a) => { if (a.faculty_id) ids.add(str(a.faculty_id)); });
    subjects.forEach((s) => { if (s.faculty_id) ids.add(str(s.faculty_id)); });
    return Array.from(ids);
  }, [allocations, subjects]);

  const [open, setOpen] = useState(false);
  const [subjectCode, setSubjectCode] = useState(str(unassigned[0]?.code || subjects[0]?.code, ""));
  const [facultyId, setFacultyId] = useState(str(facultyOptions[0], "USR-FAC-1"));
  const [customFac, setCustomFac] = useState("");
  const [section, setSection] = useState("A");
  const [semester, setSemester] = useState("5");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  async function handleAssign(e: React.FormEvent) {
    e.preventDefault();
    const fid = (facultyId === "__custom__" ? customFac : facultyId).trim();
    if (!subjectCode || !fid) {
      setErr("Subject and faculty ID are required.");
      return;
    }
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>("/api/academic-admin/allocations", {
        method: "POST",
        body: JSON.stringify({
          subject_code: subjectCode,
          faculty_id: fid,
          section: section.trim() || "A",
          semester: Math.max(1, num(semester, 5)),
        }),
      });
      if (res.ok === false || res.error) setErr(str(res.error, "Allocation failed."));
      else {
        setOpen(false);
        const msg = `Assigned ${subjectCode} to ${fid} (Sec ${section.trim() || "A"}).`;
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
        title="Faculty Subject Assignment"
        subtitle="Assign faculty to subjects, sections, and semesters (notifies Faculty & HOD)"
        action={<button type="button" className="btn btn-sm btn-primary" onClick={() => setOpen(true)}><Plus size={13} /> Assign Faculty</button>}
      />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />

      <div className="kpi-grid">
        <KpiCard label="Total Allocations" value={allocations.length} sub="Active mappings" icon={<Users size={16} />} />
        <KpiCard label="Unassigned Subjects" value={unassigned.length} sub="Require faculty" icon={<AlertTriangle size={16} />} tone={unassigned.length > 0 ? "danger" : "success"} />
        <KpiCard label="Timetable Slots" value={timetable.length} sub="Scheduled classes" />
      </div>

      {unassigned.length > 0 && (
        <SectionCard title={`Unassigned Subjects (${unassigned.length})`} subtitle="Action required before timetable publication">
          <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
            {unassigned.map((s) => (
              <button key={str(s.code)} type="button" className="btn btn-sm btn-outline" onClick={() => { setSubjectCode(str(s.code)); setSemester(str(s.semester, "5")); setOpen(true); }}>
                + Assign {str(s.code)} ({str(s.name)})
              </button>
            ))}
          </div>
        </SectionCard>
      )}

      <SectionCard title={`Current Allocations (${allocations.length})`}>
        {allocations.length === 0 ? <EmptyState title="No allocations yet" description="Assign faculty to subjects using the button above." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Subject Code</th><th>Faculty ID</th><th>Section</th><th>Semester</th></tr></thead>
              <tbody>
                {allocations.map((a) => (
                  <tr key={str(a.id)}>
                    <td className="tabular">{str(a.id)}</td>
                    <td className="tabular"><strong>{str(a.subject_code)}</strong></td>
                    <td className="tabular">{str(a.faculty_id)}</td>
                    <td>{str(a.section, "A")}</td>
                    <td className="tabular">Sem {str(a.semester)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <Modal open={open} title="Assign Faculty to Subject" onClose={() => setOpen(false)}>
        <form onSubmit={handleAssign} className="stack" style={{ gap: 12 }}>
          <div className="field">
            <label htmlFor="al-subj">Subject</label>
            <select id="al-subj" value={subjectCode} onChange={(e) => setSubjectCode(e.target.value)} required>
              {subjects.map((s) => <option key={str(s.code)} value={str(s.code)}>{str(s.code)} — {str(s.name)} (Sem {str(s.semester)})</option>)}
            </select>
          </div>
          <div className="field">
            <label htmlFor="al-fac">Faculty</label>
            <select id="al-fac" value={facultyId} onChange={(e) => setFacultyId(e.target.value)}>
              {facultyOptions.map((fid) => <option key={fid} value={fid}>{fid}</option>)}
              <option value="__custom__">Enter another faculty ID...</option>
            </select>
          </div>
          {facultyId === "__custom__" && (
            <div className="field">
              <label htmlFor="al-fac-custom">Faculty ID</label>
              <input id="al-fac-custom" value={customFac} onChange={(e) => setCustomFac(e.target.value)} placeholder="e.g., USR-FAC-2" required />
            </div>
          )}
          <div className="grid-2">
            <div className="field"><label htmlFor="al-sec">Section</label><input id="al-sec" value={section} onChange={(e) => setSection(e.target.value)} required /></div>
            <div className="field"><label htmlFor="al-sem">Semester</label><input id="al-sem" type="number" min={1} max={10} value={semester} onChange={(e) => setSemester(e.target.value)} required /></div>
          </div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Assigning..." : "Assign Faculty"}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

/* ─── 14. Class & Section Management ────────────────────────────────────── */
export function ClassSectionView({ data }: { data: FacultyRecord }) {
  const allocations = asArray(data.allocations);
  const timetable = asArray(data.timetable);
  const batches = asArray(data.batches);
  const sections = Array.from(new Set([...allocations.map((a) => str(a.section, "A")), ...timetable.map((t) => str(t.section, "A"))]));

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Class and Section Management" subtitle="Active sections derived from allocations, timetables, and batches" badge="API Pending (Write)" />
      <PendingApiBanner endpoints={["POST /api/academic-admin/sections"]} note="Section views aggregate live allocations, timetable slots, and batches." />
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(280px, 1fr))", gap: 14 }}>
        {(sections.length ? sections : ["A"]).map((sec) => (
          <SectionCard key={sec} title={`Section ${sec}`} subtitle={`${allocations.filter((a) => str(a.section, "A") === sec).length} subject allocation(s)`}>
            <div className="kv-grid">
              <div><div className="kv-key">Timetable Slots</div><div className="kv-val tabular">{timetable.filter((t) => str(t.section, "A") === sec).length}</div></div>
              <div><div className="kv-key">Batches</div><div className="kv-val tabular">{batches.filter((b) => str(b.section, "A") === sec).length}</div></div>
            </div>
          </SectionCard>
        ))}
      </div>
    </div>
  );
}

/* ─── 15. Batch Management (LIVE: GET & POST /api/academic-admin/batches) ─ */
export function BatchManagementView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const [batches, setBatches] = useState<FacultyRecord[]>(asArray(data.batches));
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [course, setCourse] = useState("B.Tech");
  const [branch, setBranch] = useState("CSE");
  const [semester, setSemester] = useState("5");
  const [section, setSection] = useState("A");
  const [strength, setStrength] = useState("60");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  useEffect(() => {
    let active = true;
    boltFetch<{ batches?: FacultyRecord[] }>("/api/academic-admin/batches")
      .then((res) => { if (active && Array.isArray(res?.batches)) setBatches(res.batches); })
      .catch(() => {});
    return () => { active = false; };
  }, [data]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) {
      setErr("Batch name is required.");
      return;
    }
    if (batches.some((b) => str(b.name).toLowerCase() === name.trim().toLowerCase())) {
      setErr(`Batch "${name.trim()}" already exists.`);
      return;
    }
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>("/api/academic-admin/batches", {
        method: "POST",
        body: JSON.stringify({
          name: name.trim(),
          course: course.trim() || "B.Tech",
          branch: branch.trim() || "CSE",
          semester: Math.max(1, num(semester, 5)),
          section: section.trim() || "A",
          strength: Math.max(1, num(strength, 60)),
        }),
      });
      if (res.ok === false || res.error) setErr(str(res.error, "Failed to create batch."));
      else {
        setOpen(false);
        setName("");
        const msg = `Created batch "${name.trim()}".`;
        setOk(msg);
        if (res.batch) setBatches((p) => [...p, res.batch as FacultyRecord]);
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
        title="Batch Management"
        subtitle="Manage student batches for classes, labs, and tutorials (duplicate names blocked)"
        action={<button type="button" className="btn btn-sm btn-primary" onClick={() => setOpen(true)}><Plus size={13} /> Create Batch</button>}
      />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />

      <SectionCard title={`Batches (${batches.length})`}>
        {batches.length === 0 ? <EmptyState title="No batches yet" description="Create a batch for lab or section grouping." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Batch Name</th><th>Course / Branch</th><th>Sem / Sec</th><th>Strength</th><th>Status</th></tr></thead>
              <tbody>
                {batches.map((b) => (
                  <tr key={str(b.id)}>
                    <td className="tabular">{str(b.id)}</td>
                    <td><strong>{str(b.name)}</strong></td>
                    <td>{str(b.course)} · {str(b.branch)}</td>
                    <td className="tabular">Sem {str(b.semester)} · {str(b.section, "A")}</td>
                    <td className="tabular">{num(b.strength)}</td>
                    <td><StatusBadge value={b.status || "Active"} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <Modal open={open} title="Create Batch" onClose={() => setOpen(false)}>
        <form onSubmit={handleCreate} className="stack" style={{ gap: 12 }}>
          <div className="field"><label htmlFor="bat-name">Batch Name</label><input id="bat-name" value={name} onChange={(e) => setName(e.target.value)} required placeholder="CSE-5A-B1" /></div>
          <div className="grid-2">
            <div className="field"><label htmlFor="bat-c">Course</label><input id="bat-c" value={course} onChange={(e) => setCourse(e.target.value)} required /></div>
            <div className="field"><label htmlFor="bat-b">Branch</label><input id="bat-b" value={branch} onChange={(e) => setBranch(e.target.value)} required /></div>
          </div>
          <div className="grid-3">
            <div className="field"><label htmlFor="bat-s">Semester</label><input id="bat-s" type="number" min={1} max={10} value={semester} onChange={(e) => setSemester(e.target.value)} required /></div>
            <div className="field"><label htmlFor="bat-sec">Section</label><input id="bat-sec" value={section} onChange={(e) => setSection(e.target.value)} required /></div>
            <div className="field"><label htmlFor="bat-str">Strength</label><input id="bat-str" type="number" min={1} value={strength} onChange={(e) => setStrength(e.target.value)} required /></div>
          </div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Creating..." : "Create Batch"}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
