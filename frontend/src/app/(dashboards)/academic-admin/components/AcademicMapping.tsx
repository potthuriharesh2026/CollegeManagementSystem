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
  str,
} from "@/app/(dashboards)/faculty/components/FacultyShared";

/* ─── 11. Student Enrollment ────────────────────────────────────────────── */
export function StudentEnrollmentView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const admissions = asArray(data.admissions);
  const students = asArray(data.students);
  const kpis = (data.kpis || {}) as FacultyRecord;
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [rollNo, setRollNo] = useState("");
  const [email, setEmail] = useState("");
  const [semester, setSemester] = useState("1");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [csvInfo, setCsvInfo] = useState("");

  async function handleEnroll(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      await boltFetch("/api/academic-admin/enrollments", {
        method: "POST",
        body: JSON.stringify({
          name: name.trim(),
          roll_no: rollNo.trim() || undefined,
          email: email.trim() || undefined,
          semester: Number(semester),
        }),
      });
      setOpen(false);
      setName("");
      setRollNo("");
      setEmail("");
      setCsvInfo("Student enrolled successfully.");
      onUpdated("Student enrolled successfully.");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Failed to enroll student.");
    } finally {
      setBusy(false);
    }
  }

  async function handleCsvUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setErr("");
    try {
      const text = await file.text();
      const lines = text.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
      const dataLines = lines[0]?.toLowerCase().includes("name") ? lines.slice(1) : lines;
      const rows = dataLines.map((line) => {
        const [colName = "", colRoll = "", colEmail = "", colSem = "1"] = line.split(",").map((c) => c.trim());
        return {
          name: colName,
          roll_no: colRoll || undefined,
          email: colEmail || undefined,
          semester: Number(colSem) || 1,
        };
      }).filter((r) => r.name);
      if (rows.length === 0) {
        setErr("No valid student rows found in CSV (expected columns: name,roll_no,email,semester).");
        return;
      }
      const res = await boltFetch<{ imported?: number }>("/api/academic-admin/enrollments/bulk-import", {
        method: "POST",
        body: JSON.stringify({ rows }),
      });
      const count = num(res.imported, rows.length);
      setCsvInfo(`Imported ${count} student record(s) from "${file.name}".`);
      onUpdated(`Bulk imported ${count} student record(s).`);
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Bulk CSV import failed.");
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Student Enrollment"
        subtitle="Program enrollment, pending admissions mapping, and bulk CSV import"
        action={
          <div className="row" style={{ gap: 8 }}>
            <label className="btn btn-sm btn-outline" style={{ cursor: "pointer" }}>
              <Upload size={13} /> Bulk Import CSV
              <input type="file" accept=".csv,.txt" hidden onChange={handleCsvUpload} disabled={busy} />
            </label>
            <button type="button" className="btn btn-sm btn-primary" onClick={() => setOpen(true)}>
              <Plus size={13} /> Enroll Student
            </button>
          </div>
        }
      />
      <InlineFeedback error={err} success={csvInfo} onClearError={() => setErr("")} onClearSuccess={() => setCsvInfo("")} />

      <div className="kpi-grid">
        <KpiCard label="Enrolled Students" value={num(kpis.enrolled_students, students.length)} sub="Active institutional count" icon={<Users size={16} />} />
        <KpiCard label="Admissions Records" value={admissions.length} sub="Total entries" icon={<Users size={16} />} />
        <KpiCard label="Pending Mapping" value={num(kpis.pending_mappings)} sub="Awaiting confirmation" icon={<AlertTriangle size={16} />} tone={num(kpis.pending_mappings) > 0 ? "danger" : "success"} />
      </div>

      <SectionCard title={`Enrolled Students (${students.length})`}>
        {students.length === 0 ? <EmptyState title="No enrolled students" description="Use Enroll Student or Bulk Import CSV to add students." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Roll No</th><th>Name</th><th>Semester</th><th>Section</th><th>Batch</th></tr></thead>
              <tbody>
                {students.map((s) => (
                  <tr key={str(s.id || s.roll_no)}>
                    <td className="tabular"><strong>{str(s.roll_no)}</strong></td>
                    <td>{str(s.name)}</td>
                    <td className="tabular">Sem {num(s.semester, 1)}</td>
                    <td>{str(s.section, "A")}</td>
                    <td>{str(s.batch, "—")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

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

      <Modal open={open} title="Enroll Student" onClose={() => setOpen(false)}>
        <form onSubmit={handleEnroll} className="stack" style={{ gap: 12 }}>
          <div className="field"><label htmlFor="enr-name">Full Name</label><input id="enr-name" value={name} onChange={(e) => setName(e.target.value)} required placeholder="Aarav Sharma" /></div>
          <div className="grid-2">
            <div className="field"><label htmlFor="enr-roll">Roll No (optional)</label><input id="enr-roll" value={rollNo} onChange={(e) => setRollNo(e.target.value)} placeholder="26CSE101" /></div>
            <div className="field"><label htmlFor="enr-sem">Semester</label><input id="enr-sem" type="number" min={1} max={10} value={semester} onChange={(e) => setSemester(e.target.value)} required /></div>
          </div>
          <div className="field"><label htmlFor="enr-email">Email (optional)</label><input id="enr-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="student@cms.edu" /></div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Enrolling…" : "Enroll Student"}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

/* ─── 12. Student Academic Mapping ──────────────────────────────────────── */
export function StudentAcademicMappingView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const admissions = asArray(data.admissions);
  const students = asArray(data.students);
  const batches = asArray(data.batches);
  const [editing, setEditing] = useState<FacultyRecord | null>(null);
  const [semester, setSemester] = useState("1");
  const [section, setSection] = useState("A");
  const [batch, setBatch] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  function openEdit(s: FacultyRecord) {
    setEditing(s);
    setSemester(str(s.semester, "1"));
    setSection(str(s.section, "A"));
    setBatch(str(s.batch, ""));
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    if (!editing) return;
    setBusy(true);
    setErr("");
    try {
      await boltFetch(`/api/academic-admin/students/${str(editing.id)}/mapping`, {
        method: "PATCH",
        body: JSON.stringify({
          semester: Number(semester),
          section: section.trim() || "A",
          batch: batch.trim() || undefined,
        }),
      });
      const label = str(editing.roll_no || editing.name);
      setEditing(null);
      setOk(`Updated academic placement for ${label}.`);
      onUpdated(`Updated academic placement for ${label}.`);
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Failed to update student mapping.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Student Academic Mapping" subtitle="Course, branch, regulation, semester, section, and batch placement" />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />
      <div className="kpi-grid">
        <KpiCard label="Mapped Students" value={students.length} sub="Active placements" icon={<Users size={16} />} />
        <KpiCard label="Pending Mappings" value={admissions.filter((a) => str(a.status) !== "Confirmed").length} sub="Require verification" icon={<AlertTriangle size={16} />} />
        <KpiCard label="Active Batches" value={batches.length} sub="Available for assignment" icon={<Layers size={16} />} />
      </div>

      <SectionCard title={`Student Placement Directory (${students.length})`}>
        {students.length === 0 ? <EmptyState title="No student records" description="Enrolled students appear here for section & batch mapping." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Roll No</th><th>Student</th><th>Semester</th><th>Section</th><th>Batch</th><th>Action</th></tr></thead>
              <tbody>
                {students.map((s) => (
                  <tr key={str(s.id || s.roll_no)}>
                    <td className="tabular"><strong>{str(s.roll_no)}</strong></td>
                    <td>{str(s.name)}</td>
                    <td className="tabular">Sem {num(s.semester, 1)}</td>
                    <td>{str(s.section, "A")}</td>
                    <td>{str(s.batch, "—")}</td>
                    <td>
                      <button type="button" className="btn btn-sm" onClick={() => openEdit(s)}>Edit Mapping</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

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

      <Modal open={Boolean(editing)} title={`Map Student — ${str(editing?.name || editing?.roll_no)}`} onClose={() => setEditing(null)}>
        <form onSubmit={handleSave} className="stack" style={{ gap: 12 }}>
          <div className="grid-2">
            <div className="field"><label htmlFor="map-sem">Semester</label><input id="map-sem" type="number" min={1} max={10} value={semester} onChange={(e) => setSemester(e.target.value)} required /></div>
            <div className="field"><label htmlFor="map-sec">Section</label><input id="map-sec" value={section} onChange={(e) => setSection(e.target.value)} required /></div>
          </div>
          <div className="field"><label htmlFor="map-batch">Batch (optional)</label><input id="map-batch" value={batch} onChange={(e) => setBatch(e.target.value)} placeholder="2026-30" /></div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setEditing(null)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Save Placement"}</button>
          </div>
        </form>
      </Modal>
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
  const facultyList = asArray(data.faculty);

  // Build real faculty ID options from live faculty directory + allocations/subjects
  const facultyOptions = useMemo(() => {
    const map = new Map<string, string>();
    facultyList.forEach((f) => {
      const fid = str(f.id);
      if (fid) map.set(fid, `${str(f.name, fid)} (${str(f.email, fid)})`);
    });
    allocations.forEach((a) => {
      const fid = str(a.faculty_id);
      if (fid && !map.has(fid)) map.set(fid, str(a.faculty, fid));
    });
    subjects.forEach((s) => {
      const fid = str(s.faculty_id);
      if (fid && !map.has(fid)) map.set(fid, fid);
    });
    return Array.from(map.entries()).map(([id, label]) => ({ id, label }));
  }, [facultyList, allocations, subjects]);

  const [open, setOpen] = useState(false);
  const [subjectCode, setSubjectCode] = useState(str(unassigned[0]?.code || subjects[0]?.code, ""));
  const [facultyId, setFacultyId] = useState(str(facultyOptions[0]?.id, "__custom__"));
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
              {facultyOptions.map((f) => <option key={f.id} value={f.id}>{f.label}</option>)}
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
export function ClassSectionView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const allocations = asArray(data.allocations);
  const timetable = asArray(data.timetable);
  const batches = asArray(data.batches);
  const apiSections = asArray(data.sections);
  const [open, setOpen] = useState(false);
  const [sectionName, setSectionName] = useState("");
  const [semester, setSemester] = useState("1");
  const [capacity, setCapacity] = useState("60");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  const sections = Array.from(
    new Set([
      ...apiSections.map((s) => str(s.section, "A")),
      ...allocations.map((a) => str(a.section, "A")),
      ...timetable.map((t) => str(t.section, "A")),
    ])
  ).sort();

  async function handleAddSection(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      const code = sectionName.trim().toUpperCase();
      await boltFetch("/api/academic-admin/sections", {
        method: "POST",
        body: JSON.stringify({
          section: code,
          semester: Number(semester),
          capacity: Number(capacity),
        }),
      });
      setOpen(false);
      setSectionName("");
      setOk(`Section ${code} created.`);
      onUpdated(`Section ${code} created.`);
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Failed to create section.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Class and Section Management"
        subtitle="Active sections across allocations, timetables, and student batches"
        action={<button type="button" className="btn btn-sm btn-primary" onClick={() => setOpen(true)}><Plus size={13} /> Add Section</button>}
      />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(280px, 1fr))", gap: 14 }}>
        {(sections.length ? sections : ["A"]).map((sec) => {
          const secMeta = apiSections.find((s) => str(s.section) === sec);
          return (
            <SectionCard
              key={sec}
              title={`Section ${sec}`}
              subtitle={`${allocations.filter((a) => str(a.section, "A") === sec).length} subject allocation(s)`}
            >
              <div className="kv-grid">
                <div><div className="kv-key">Timetable Slots</div><div className="kv-val tabular">{timetable.filter((t) => str(t.section, "A") === sec).length}</div></div>
                <div><div className="kv-key">Batches</div><div className="kv-val tabular">{batches.filter((b) => str(b.section, "A") === sec).length}</div></div>
                {secMeta ? <div><div className="kv-key">Capacity</div><div className="kv-val tabular">{num(secMeta.capacity, 60)}</div></div> : null}
              </div>
            </SectionCard>
          );
        })}
      </div>

      <Modal open={open} title="Add Class Section" onClose={() => setOpen(false)}>
        <form onSubmit={handleAddSection} className="stack" style={{ gap: 12 }}>
          <div className="grid-3">
            <div className="field"><label htmlFor="sec-code">Section</label><input id="sec-code" value={sectionName} onChange={(e) => setSectionName(e.target.value)} required placeholder="C" maxLength={8} /></div>
            <div className="field"><label htmlFor="sec-sem">Semester</label><input id="sec-sem" type="number" min={1} max={10} value={semester} onChange={(e) => setSemester(e.target.value)} required /></div>
            <div className="field"><label htmlFor="sec-cap">Capacity</label><input id="sec-cap" type="number" min={1} value={capacity} onChange={(e) => setCapacity(e.target.value)} required /></div>
          </div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Create Section"}</button>
          </div>
        </form>
      </Modal>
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
