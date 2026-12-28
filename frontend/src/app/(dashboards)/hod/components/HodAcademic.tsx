"use client";

import React, { useMemo, useState } from "react";
import { BookOpen, Building2, Eye, Search, Users } from "lucide-react";
import { KpiCard, Modal, ProgressBarRow, SectionCard, StatusBadge } from "@/components/ui/Primitives";
import {
  asArray,
  csvDownload,
  EmptyState,
  ExportButtons,
  FacultyRecord,
  num,
  PageHeader,
  str,
} from "@/app/(dashboards)/faculty/components/FacultyShared";

/* ─── Department Profile ────────────────────────────────────────────────── */
export function HodDepartmentProfileView({ data }: { data: FacultyRecord }) {
  const dept = (data.department || {}) as FacultyRecord;
  const inst = (data.institution || {}) as FacultyRecord;
  const profile = (data.profile || {}) as FacultyRecord;
  const kpis = (data.kpis || {}) as FacultyRecord;

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Department Profile"
        subtitle="Official department identity, leadership details, and institutional summary"
        readOnly
      />
      <div className="kpi-grid">
        <KpiCard label="Department Code" value={str(dept.code || dept.id)} sub={str(dept.name)} icon={<Building2 size={16} />} />
        <KpiCard label="Faculty Strength" value={num(kpis.faculty_count)} sub="Active teaching staff" icon={<Users size={16} />} />
        <KpiCard label="Student Strength" value={num(kpis.student_count)} sub="Enrolled students" icon={<Users size={16} />} />
        <KpiCard label="Active Subjects" value={num(kpis.active_subjects)} sub="Current semester" icon={<BookOpen size={16} />} />
      </div>
      <div className="grid-2">
        <SectionCard title="Department Information" subtitle="Configured by Super Admin / Academic Admin">
          <div className="kv-grid">
            <div><div className="kv-key">Department Name</div><div className="kv-val">{str(dept.name)}</div></div>
            <div><div className="kv-key">Department Code</div><div className="kv-val tabular">{str(dept.code || dept.id)}</div></div>
            <div><div className="kv-key">Institution</div><div className="kv-val">{str(inst.name, "College Management System")}</div></div>
            <div><div className="kv-key">Academic Year</div><div className="kv-val tabular">{str(inst.academic_year, "2026-27")}</div></div>
          </div>
        </SectionCard>
        <SectionCard title="Head of Department" subtitle="Authenticated HOD account">
          <div className="kv-grid">
            <div><div className="kv-key">Name</div><div className="kv-val">{str(profile.name)}</div></div>
            <div><div className="kv-key">Email</div><div className="kv-val">{str(profile.email)}</div></div>
            <div><div className="kv-key">Designation</div><div className="kv-val">{str(profile.designation, "Head of Department")}</div></div>
            <div><div className="kv-key">Status</div><div className="kv-val"><StatusBadge value={profile.status || "Active"} /></div></div>
          </div>
        </SectionCard>
      </div>
    </div>
  );
}

/* ─── Department Faculty ────────────────────────────────────────────────── */
export function HodFacultyView({ data }: { data: FacultyRecord }) {
  const faculty = asArray(data.faculty);
  const subjects = asArray(data.subjects);
  const leaves = asArray(data.faculty_leaves);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<FacultyRecord | null>(null);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return faculty;
    return faculty.filter((f) => [f.name, f.email, f.designation, f.id].some((v) => str(v, "").toLowerCase().includes(q)));
  }, [faculty, query]);

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Department Faculty" subtitle="Teaching staff directory, assigned subjects, and leave status" readOnly />
      <SectionCard
        title={`Faculty Members (${filtered.length})`}
        action={
          <div className="cms-search-box" style={{ display: "flex", width: 220 }}>
            <Search size={14} />
            <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search faculty..." />
          </div>
        }
      >
        {filtered.length === 0 ? (
          <EmptyState title="No faculty found" description="No department faculty match the search query." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Name</th><th>Designation</th><th>Subjects</th><th>Pending Leaves</th><th>Status</th><th>Action</th></tr></thead>
              <tbody>
                {filtered.map((f) => {
                  const fid = str(f.id);
                  const assigned = subjects.filter((s) => str(s.faculty_id) === fid);
                  const pLeaves = leaves.filter((l) => str(l.user_id) === fid && str(l.status) === "Pending").length;
                  return (
                    <tr key={fid}>
                      <td><strong>{str(f.name)}</strong><div className="text-muted" style={{ fontSize: 12 }}>{str(f.email)}</div></td>
                      <td>{str(f.designation, "Faculty")}</td>
                      <td className="tabular">{assigned.length}</td>
                      <td className="tabular">{pLeaves}</td>
                      <td><StatusBadge value={f.status || "Active"} /></td>
                      <td><button type="button" className="btn btn-sm" onClick={() => setSelected(f)}><Eye size={12} /> Details</button></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>
      <Modal open={Boolean(selected)} title={selected ? str(selected.name) : "Faculty"} onClose={() => setSelected(null)}>
        {selected && (
          <div className="stack" style={{ gap: 12 }}>
            <div className="kv-grid">
              <div><div className="kv-key">Employee ID</div><div className="kv-val tabular">{str(selected.emp_id || selected.id)}</div></div>
              <div><div className="kv-key">Email</div><div className="kv-val">{str(selected.email)}</div></div>
              <div><div className="kv-key">Designation</div><div className="kv-val">{str(selected.designation, "Faculty")}</div></div>
              <div><div className="kv-key">Status</div><div className="kv-val"><StatusBadge value={selected.status || "Active"} /></div></div>
            </div>
            <div>
              <strong style={{ fontSize: 13 }}>Assigned Subjects</strong>
              <div className="stack" style={{ gap: 6, marginTop: 6 }}>
                {subjects.filter((s) => str(s.faculty_id) === str(selected.id)).map((s) => (
                  <div key={str(s.code)} className="list-item" style={{ padding: "8px 12px" }}>
                    <strong>{str(s.code)} — {str(s.name)}</strong>
                    <span className="pill info">{str(s.type, "Theory")} · {str(s.credits, "0")} cr</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}

/* ─── Department Students ───────────────────────────────────────────────── */
export function HodStudentsView({ data }: { data: FacultyRecord }) {
  const students = asArray(data.students);
  const attendance = asArray(data.attendance);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<FacultyRecord | null>(null);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return students;
    return students.filter((s) => [s.name, s.roll_no, s.email, s.id].some((v) => str(v, "").toLowerCase().includes(q)));
  }, [students, query]);

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Department Students" subtitle="Enrolled department student directory and attendance summary" readOnly />
      <SectionCard
        title={`Students (${filtered.length})`}
        action={
          <div className="cms-search-box" style={{ display: "flex", width: 220 }}>
            <Search size={14} />
            <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search name or roll no..." />
          </div>
        }
      >
        {filtered.length === 0 ? (
          <EmptyState title="No students found" description="No students match the current search." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Roll No.</th><th>Name</th><th>Course / Branch</th><th>Sem / Sec</th><th>Avg Attendance</th><th>Action</th></tr></thead>
              <tbody>
                {filtered.map((st) => {
                  const sid = str(st.id);
                  const rows = attendance.filter((a) => str(a.student_id) === sid);
                  const avg = rows.length ? Math.round(rows.reduce((s, r) => s + num(r.percentage), 0) / rows.length) : null;
                  return (
                    <tr key={sid}>
                      <td className="tabular"><strong>{str(st.roll_no || sid)}</strong></td>
                      <td>{str(st.name)}<div className="text-muted" style={{ fontSize: 12 }}>{str(st.email)}</div></td>
                      <td>{str(st.course)} · {str(st.branch)}</td>
                      <td className="tabular">Sem {str(st.semester)} · {str(st.section, "A")}</td>
                      <td>{avg === null ? "—" : <StatusBadge value={avg < 75 ? `${avg}% Shortage` : `${avg}%`} />}</td>
                      <td><button type="button" className="btn btn-sm" onClick={() => setSelected(st)}><Eye size={12} /> View</button></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>
      <Modal open={Boolean(selected)} title={selected ? `${str(selected.name)} · Summary` : "Student"} onClose={() => setSelected(null)}>
        {selected && (
          <div className="stack" style={{ gap: 10 }}>
            <div className="kv-grid">
              <div><div className="kv-key">Roll No.</div><div className="kv-val tabular">{str(selected.roll_no || selected.id)}</div></div>
              <div><div className="kv-key">Course</div><div className="kv-val">{str(selected.course)} · {str(selected.branch)}</div></div>
              <div><div className="kv-key">Email</div><div className="kv-val">{str(selected.email)}</div></div>
              <div><div className="kv-key">Semester / Section</div><div className="kv-val">Sem {str(selected.semester)} · {str(selected.section, "A")}</div></div>
            </div>
            {attendance.filter((a) => str(a.student_id) === str(selected.id)).map((a) => (
              <ProgressBarRow
                key={str(a.id || a.subject_code)}
                label={str(a.subject_code)}
                valueLabel={`${num(a.attended)}/${num(a.conducted)} (${num(a.percentage)}%)`}
                percent={num(a.percentage)}
                color={num(a.percentage) < 75 ? "var(--color-danger)" : "var(--color-success)"}
              />
            ))}
          </div>
        )}
      </Modal>
    </div>
  );
}

/* ─── Subject Allocation ────────────────────────────────────────────────── */
export function HodSubjectAllocationView({ data }: { data: FacultyRecord }) {
  const subjects = asArray(data.subjects);
  const faculty = asArray(data.faculty);
  const facById = new Map(faculty.map((f) => [str(f.id), str(f.name)]));

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Subject Allocation" subtitle="Department subject-to-faculty mapping maintained by Academic Admin" readOnly />
      <SectionCard title={`Allocated Subjects (${subjects.length})`}>
        {subjects.length === 0 ? (
          <EmptyState title="No subjects mapped" description="Department subject mappings appear once published by Academic Admin." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Code</th><th>Subject Name</th><th>Type</th><th>Semester</th><th>Credits</th><th>Assigned Faculty</th></tr></thead>
              <tbody>
                {subjects.map((s) => (
                  <tr key={str(s.code)}>
                    <td className="tabular"><strong>{str(s.code)}</strong></td>
                    <td>{str(s.name)}</td>
                    <td><span className="pill info">{str(s.type, "Theory")}</span></td>
                    <td className="tabular">Sem {str(s.semester)}</td>
                    <td className="tabular">{str(s.credits, "0")}</td>
                    <td>{facById.get(str(s.faculty_id)) || str(s.faculty_id, "Unassigned")}</td>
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

/* ─── Class & Section Management ────────────────────────────────────────── */
export function HodClassesView({ data }: { data: FacultyRecord }) {
  const timetable = asArray(data.timetable);
  const students = asArray(data.students);
  const sections = Array.from(new Set(timetable.map((t) => str(t.section, "A"))));

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Class and Section Management" subtitle="Active sections, scheduled rooms, and student strength" readOnly />
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(290px, 1fr))", gap: 14 }}>
        {(sections.length ? sections : ["A"]).map((sec) => {
          const slots = timetable.filter((t) => str(t.section, "A") === sec);
          const count = students.filter((s) => !s.section || str(s.section) === sec).length;
          return (
            <SectionCard key={sec} title={`Section ${sec}`} subtitle={`${slots.length} weekly scheduled slot(s)`}>
              <div className="kv-grid">
                <div><div className="kv-key">Students</div><div className="kv-val tabular">{count}</div></div>
                <div><div className="kv-key">Rooms</div><div className="kv-val">{Array.from(new Set(slots.map((t) => str(t.room)))).join(", ") || "TBA"}</div></div>
              </div>
            </SectionCard>
          );
        })}
      </div>
    </div>
  );
}

/* ─── Faculty Workload ──────────────────────────────────────────────────── */
export function HodWorkloadView({ data }: { data: FacultyRecord }) {
  const faculty = asArray(data.faculty);
  const subjects = asArray(data.subjects);
  const timetable = asArray(data.timetable);

  const rows = faculty.map((f) => {
    const fid = str(f.id);
    const subs = subjects.filter((s) => str(s.faculty_id) === fid);
    const credits = subs.reduce((sum, s) => sum + num(s.credits), 0);
    const slots = timetable.filter((t) => str(t.faculty) === str(f.name) || subs.some((s) => str(s.code) === str(t.subject_code))).length;
    return { name: str(f.name), subjects: subs.length, credits, slots };
  });

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Faculty Workload"
        subtitle="Assigned subject count, total credits, and weekly class load"
        action={
          <ExportButtons
            onCsv={() => csvDownload("hod_faculty_workload.csv", ["Faculty", "Subjects", "Credits", "Weekly Slots"], rows.map((r) => [r.name, r.subjects, r.credits, r.slots]))}
            onPrint={() => window.print()}
          />
        }
      />
      <SectionCard title="Workload Distribution">
        <div className="stack" style={{ gap: 12 }}>
          {rows.map((r) => (
            <ProgressBarRow
              key={r.name}
              label={`${r.name} (${r.subjects} subject(s), ${r.credits} cr)`}
              valueLabel={`${r.slots} weekly slots`}
              percent={Math.min(100, (r.slots / 16) * 100)}
              color="var(--color-primary)"
            />
          ))}
        </div>
      </SectionCard>
    </div>
  );
}
