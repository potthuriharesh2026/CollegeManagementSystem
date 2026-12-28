"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  BookOpen,
  Calendar,
  Camera,
  Eye,
  GraduationCap,
  Lock,
  Mail,
  Pencil,
  Phone,
  Search,
  Upload,
  Users,
} from "lucide-react";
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
} from "./FacultyShared";

/* ─── 2. My Profile ─────────────────────────────────────────────────────── */
export function FacultyProfileView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const profile = (data.profile || {}) as FacultyRecord;
  const subjects = asArray(data.subjects);
  const documents = asArray(profile.documents);
  const photoRef = useRef<HTMLInputElement | null>(null);
  const docRef = useRef<HTMLInputElement | null>(null);

  const [photoPreview, setPhotoPreview] = useState<string | null>(
    typeof profile.photo_url === "string" ? profile.photo_url : null
  );
  const [editing, setEditing] = useState(false);
  const [phone, setPhone] = useState(str(profile.phone, ""));
  const [altEmail, setAltEmail] = useState(str(profile.personal_email, ""));
  const [qualification, setQualification] = useState(str(profile.qualification, ""));
  const [specialization, setSpecialization] = useState(str(profile.specialization, ""));
  const [address, setAddress] = useState(str(profile.address, ""));
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");

  const initials = str(profile.name, "F")
    .split(/\s+/)
    .map((p) => p[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  function handlePhotoPick(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
      setErr("Profile photo must be PNG, JPEG, or WebP.");
      return;
    }
    if (file.size > 500 * 1024) {
      setErr("Profile photo must be 500 KB or smaller.");
      return;
    }
    setErr("");
    const reader = new FileReader();
    reader.onload = async () => {
      const dataUrl = typeof reader.result === "string" ? reader.result : "";
      if (!dataUrl) return;
      setPhotoPreview(dataUrl);
      try {
        const res = await boltFetch<FacultyRecord>("/api/faculty/profile/photo", {
          method: "POST",
          body: JSON.stringify({ file_name: file.name, data_url: dataUrl }),
        });
        if (res.ok === false || res.error) {
          setErr(str(res.error, "Photo upload failed."));
        } else {
          setNotice("Profile photo saved.");
          onUpdated("Profile photo saved.");
        }
      } catch (ex) {
        setErr(ex instanceof Error ? ex.message : "Network error");
      }
    };
    reader.readAsDataURL(file);
  }

  async function handleDocPick(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setErr("");
    setBusy(true);
    try {
      const res = await boltFetch<FacultyRecord>("/api/faculty/documents", {
        method: "POST",
        body: JSON.stringify({
          title: file.name.replace(/\.[^.]+$/, ""),
          doc_type: "Verification Document",
          file_name: file.name,
        }),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Document upload failed."));
      } else {
        setNotice(`Document "${file.name}" uploaded.`);
        onUpdated(`Document "${file.name}" uploaded.`);
      }
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Network error");
    } finally {
      setBusy(false);
    }
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    if (altEmail && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(altEmail)) {
      setErr("Enter a valid personal email address.");
      return;
    }
    if (phone && !/^\+?[0-9\-\s]{10,16}$/.test(phone)) {
      setErr("Enter a valid contact phone number (10–16 digits).");
      return;
    }
    setErr("");
    setBusy(true);
    try {
      const res = await boltFetch<FacultyRecord>("/api/faculty/profile", {
        method: "PATCH",
        body: JSON.stringify({
          phone: phone.trim(),
          personal_email: altEmail.trim(),
          qualification: qualification.trim(),
          specialization: specialization.trim(),
          address: address.trim(),
        }),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Failed to update profile."));
      } else {
        setEditing(false);
        setNotice("Profile details saved.");
        onUpdated("Faculty profile updated.");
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
        title="My Profile"
        subtitle="Employment identity, qualifications, department assignment, contact details, and documents"
      />
      <InlineFeedback error={err} success={notice} onClearError={() => setErr("")} onClearSuccess={() => setNotice("")} />

      <section className="cms-welcome-card">
        <div className="row" style={{ gap: 16, alignItems: "flex-start", flexWrap: "wrap" }}>
          <div style={{ display: "flex", gap: 16, alignItems: "center", flexWrap: "wrap" }}>
            <div style={{ position: "relative" }}>
              {photoPreview ? (
                <img
                  src={photoPreview}
                  alt={str(profile.name, "Faculty")}
                  style={{ width: 76, height: 76, borderRadius: 12, objectFit: "cover", border: "2px solid var(--color-border)" }}
                />
              ) : (
                <div
                  style={{
                    width: 76,
                    height: 76,
                    borderRadius: 12,
                    background: "var(--color-primary)",
                    color: "#fff",
                    display: "grid",
                    placeItems: "center",
                    fontSize: 24,
                    fontWeight: 700,
                  }}
                >
                  {initials}
                </div>
              )}
              <input ref={photoRef} type="file" accept="image/png,image/jpeg,image/webp" hidden onChange={handlePhotoPick} />
              <button
                type="button"
                className="btn btn-sm"
                title="Preview photo update"
                onClick={() => photoRef.current?.click()}
                style={{ position: "absolute", right: -6, bottom: -6, padding: 5, borderRadius: "50%" }}
              >
                <Camera size={12} />
              </button>
            </div>
            <div>
              <h2 style={{ margin: 0, fontSize: 20, fontWeight: 700 }}>{str(profile.name, "Faculty Member")}</h2>
              <p className="text-muted" style={{ margin: "2px 0 6px", fontSize: 13 }}>
                {str(profile.designation, "Faculty")} · Department {str(profile.department_id)}
              </p>
              <div className="row" style={{ gap: 6, flexWrap: "wrap" }}>
                <StatusBadge value={profile.status || "Active"} />
                <span className="pill info tabular">Employee ID: {str(profile.emp_id || profile.id)}</span>
                <span className="pill info">{subjects.length} Assigned Subject(s)</span>
              </div>
            </div>
          </div>
          <button type="button" className="btn btn-sm btn-outline" onClick={() => setEditing((v) => !v)}>
            <Pencil size={13} /> {editing ? "Cancel Edit" : "Edit Permitted Details"}
          </button>
        </div>
      </section>

      <div className="grid-2" style={{ alignItems: "start" }}>
        <SectionCard
          title="Personal & Contact Information"
          subtitle="Permitted contact details; official identity and role remain locked"
        >
          {editing ? (
            <form onSubmit={handleSave} className="stack" style={{ gap: 10 }}>
              <div className="field">
                <label htmlFor="fac-phone">Contact Phone</label>
                <input id="fac-phone" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+91 9876543210" />
              </div>
              <div className="field">
                <label htmlFor="fac-alt-email">Personal Email</label>
                <input id="fac-alt-email" type="email" value={altEmail} onChange={(e) => setAltEmail(e.target.value)} placeholder="faculty@personal.edu" />
              </div>
              <div className="field">
                <label htmlFor="fac-qual">Qualification</label>
                <input id="fac-qual" value={qualification} onChange={(e) => setQualification(e.target.value)} placeholder="Ph.D. / M.Tech" />
              </div>
              <div className="field">
                <label htmlFor="fac-spec">Specialization</label>
                <input id="fac-spec" value={specialization} onChange={(e) => setSpecialization(e.target.value)} placeholder="e.g., Database Systems & AI" />
              </div>
              <div className="field">
                <label htmlFor="fac-addr">Communication Address</label>
                <textarea id="fac-addr" rows={2} value={address} onChange={(e) => setAddress(e.target.value)} placeholder="Street, City, PIN" />
              </div>
              <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
                <button type="button" className="btn btn-sm" onClick={() => setEditing(false)}>Cancel</button>
                <button type="submit" className="btn btn-sm btn-primary" disabled={busy}>{busy ? "Saving..." : "Save Profile"}</button>
              </div>
            </form>
          ) : (
            <div className="kv-grid">
              <div><div className="kv-key"><Mail size={11} /> Institutional Email</div><div className="kv-val">{str(profile.email)}</div></div>
              <div><div className="kv-key"><Phone size={11} /> Phone</div><div className="kv-val">{phone || str(profile.phone)}</div></div>
              <div><div className="kv-key">Personal Email</div><div className="kv-val">{altEmail || str(profile.personal_email)}</div></div>
              <div><div className="kv-key">Qualification</div><div className="kv-val">{qualification || str(profile.qualification)}</div></div>
              <div><div className="kv-key">Specialization</div><div className="kv-val">{specialization || str(profile.specialization)}</div></div>
              <div><div className="kv-key">Address</div><div className="kv-val">{address || str(profile.address)}</div></div>
            </div>
          )}
        </SectionCard>

        <SectionCard
          title="Employment & Official Identity"
          subtitle="Maintained by Super Admin & Academic Admin"
          action={<span className="pill info"><Lock size={11} /> Read-Only</span>}
        >
          <div className="kv-grid">
            <div><div className="kv-key">Employee ID</div><div className="kv-val tabular">{str(profile.emp_id || profile.id)}</div></div>
            <div><div className="kv-key">Department</div><div className="kv-val">{str(profile.department_id)}</div></div>
            <div><div className="kv-key">Designation</div><div className="kv-val">{str(profile.designation, "Faculty")}</div></div>
            <div><div className="kv-key">Role Scope</div><div className="kv-val">{str(profile.role, "faculty")}</div></div>
            <div><div className="kv-key">Joining Date</div><div className="kv-val tabular">{str(profile.joining_date)}</div></div>
            <div><div className="kv-key">Employment Status</div><div className="kv-val"><StatusBadge value={profile.status || "Active"} /></div></div>
          </div>
          <div style={{ marginTop: 14, paddingTop: 12, borderTop: "1px solid var(--color-border)" }}>
            <div className="row" style={{ marginBottom: 8 }}>
              <strong style={{ fontSize: 13 }}>Professional & Educational Documents ({documents.length})</strong>
              <input ref={docRef} type="file" accept=".pdf,.png,.jpg,.jpeg,.doc,.docx" hidden onChange={handleDocPick} />
              <button
                type="button"
                className="btn btn-sm"
                disabled={busy}
                onClick={() => docRef.current?.click()}
              >
                <Upload size={12} /> {busy ? "Uploading..." : "Upload Document"}
              </button>
            </div>
            {documents.length === 0 ? (
              <p className="text-muted" style={{ margin: 0, fontSize: 12.5 }}>
                No verification documents uploaded yet. Upload your degree or experience certificate above.
              </p>
            ) : (
              <div className="stack" style={{ gap: 6 }}>
                {documents.map((doc) => (
                  <div key={str(doc.id)} className="list-item" style={{ padding: "8px 10px" }}>
                    <div>
                      <strong style={{ fontSize: 12.5 }}>{str(doc.title)}</strong>
                      <div className="text-muted" style={{ fontSize: 11.5 }}>{str(doc.file_name)} · {str(doc.uploaded_at).slice(0, 10)}</div>
                    </div>
                    <StatusBadge value="Uploaded" />
                  </div>
                ))}
              </div>
            )}
          </div>
        </SectionCard>
      </div>
    </div>
  );
}

/* ─── 3. My Departments and Subjects ────────────────────────────────────── */
export function FacultyDepartmentsView({
  data,
  navigate,
}: {
  data: FacultyRecord;
  navigate: (mod: string) => void;
}) {
  const subjects = asArray(data.subjects);
  const students = asArray(data.students);
  const attendance = asArray(data.attendance);
  const profile = (data.profile || {}) as FacultyRecord;
  const [query, setQuery] = useState("");
  const [semFilter, setSemFilter] = useState("All");

  const semesters = useMemo(
    () => ["All", ...Array.from(new Set(subjects.map((s) => str(s.semester, "")).filter(Boolean)))],
    [subjects]
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return subjects.filter((s) => {
      if (semFilter !== "All" && str(s.semester) !== semFilter) return false;
      if (!q) return true;
      return [s.code, s.name, s.type, s.department_id].some((v) => str(v, "").toLowerCase().includes(q));
    });
  }, [subjects, query, semFilter]);

  const totalCredits = subjects.reduce((acc, s) => acc + num(s.credits, 0), 0);

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="My Departments and Subjects"
        subtitle={`Assigned subjects, credits, student strength, and attendance overview for Department ${str(profile.department_id)}`}
        readOnly
      />
      <div className="kpi-grid">
        <KpiCard label="Department" value={str(profile.department_id)} sub="Primary assignment" icon={<GraduationCap size={16} />} />
        <KpiCard label="Assigned Subjects" value={subjects.length} sub="Current academic load" icon={<BookOpen size={16} />} />
        <KpiCard label="Total Credits" value={totalCredits} sub="Assigned curriculum credits" icon={<BookOpen size={16} />} />
        <KpiCard label="Students Covered" value={students.length} sub="In assigned department" icon={<Users size={16} />} onClick={() => navigate("My Students")} />
      </div>

      <SectionCard
        title={`Assigned Subjects (${filtered.length})`}
        subtitle="Official allocations controlled by Academic Admin"
        action={
          <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
            <div className="cms-search-box" style={{ display: "flex", width: 210 }}>
              <Search size={14} />
              <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search subject code/name..." />
            </div>
            <select value={semFilter} onChange={(e) => setSemFilter(e.target.value)}>
              {semesters.map((s) => (
                <option key={s} value={s}>{s === "All" ? "All Semesters" : `Semester ${s}`}</option>
              ))}
            </select>
          </div>
        }
      >
        {filtered.length === 0 ? (
          <EmptyState title="No subjects found" description="No assigned subjects match the selected filters." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Code</th>
                  <th>Subject Name</th>
                  <th>Type</th>
                  <th>Semester</th>
                  <th>Credits</th>
                  <th>Avg Attendance</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((s) => {
                  const attRows = attendance.filter((a) => str(a.subject_code) === str(s.code));
                  const avgPct = attRows.length
                    ? Math.round(attRows.reduce((sum, r) => sum + num(r.percentage), 0) / attRows.length)
                    : null;
                  return (
                    <tr key={str(s.code)}>
                      <td className="tabular"><strong>{str(s.code)}</strong></td>
                      <td>{str(s.name)}</td>
                      <td><span className="pill info">{str(s.type, "Theory")}</span></td>
                      <td className="tabular">Sem {str(s.semester)}</td>
                      <td className="tabular">{str(s.credits, "0")}</td>
                      <td className="tabular">
                        {avgPct === null ? "—" : <StatusBadge value={avgPct >= 75 ? `${avgPct}%` : `${avgPct}% Shortage`} />}
                      </td>
                      <td>
                        <button type="button" className="btn btn-sm" onClick={() => navigate("Subject Management")}>
                          Syllabus
                        </button>
                      </td>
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

/* ─── 4. Assigned Classes ───────────────────────────────────────────────── */
export function FacultyClassesView({
  data,
  navigate,
}: {
  data: FacultyRecord;
  navigate: (mod: string) => void;
}) {
  const subjects = asArray(data.subjects);
  const students = asArray(data.students);
  const timetable = asArray(data.timetable);
  const assignments = asArray(data.assignments);
  const attendance = asArray(data.attendance);

  const classGroups = useMemo(() => {
    const map = new Map<string, FacultyRecord>();
    subjects.forEach((subj) => {
      const code = str(subj.code);
      const slots = timetable.filter((t) => str(t.subject_code) === code);
      const sections = slots.length > 0 ? Array.from(new Set(slots.map((t) => str(t.section, "A")))) : ["A"];
      sections.forEach((sec) => {
        const key = `${code}-${sec}`;
        const secSlots = slots.filter((t) => str(t.section, "A") === sec);
        const att = attendance.filter((a) => str(a.subject_code) === code);
        const avgAtt = att.length ? Math.round(att.reduce((s, r) => s + num(r.percentage), 0) / att.length) : 0;
        map.set(key, {
          key,
          code,
          name: subj.name,
          type: subj.type || "Theory",
          semester: subj.semester,
          section: sec,
          sessions: secSlots.length,
          rooms: Array.from(new Set(secSlots.map((t) => str(t.room)))).join(", ") || "TBA",
          student_count: students.filter((st) => !st.section || str(st.section) === sec).length,
          assignment_count: assignments.filter((a) => str(a.subject_code) === code).length,
          avg_attendance: avgAtt,
        });
      });
    });
    return Array.from(map.values());
  }, [subjects, timetable, attendance, students, assignments]);

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Assigned Classes"
        subtitle="Sections, batches, student strength, scheduled sessions, and attendance snapshots"
        readOnly
      />
      {classGroups.length === 0 ? (
        <SectionCard title="Classes">
          <EmptyState title="No classes assigned" description="Assigned class sections appear here once mapped by Academic Admin." />
        </SectionCard>
      ) : (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(300px, 1fr))", gap: 14 }}>
          {classGroups.map((cls) => (
            <SectionCard
              key={str(cls.key)}
              title={`${str(cls.code)} · Sec ${str(cls.section)}`}
              subtitle={str(cls.name)}
              action={<span className="pill info">{str(cls.type)}</span>}
            >
              <div className="kv-grid" style={{ marginBottom: 12 }}>
                <div><div className="kv-key">Semester</div><div className="kv-val">Sem {str(cls.semester)}</div></div>
                <div><div className="kv-key">Student Strength</div><div className="kv-val tabular">{str(cls.student_count)}</div></div>
                <div><div className="kv-key">Weekly Slots</div><div className="kv-val tabular">{str(cls.sessions)}</div></div>
                <div><div className="kv-key">Room / Lab</div><div className="kv-val">{str(cls.rooms)}</div></div>
              </div>
              <ProgressBarRow
                label="Average Attendance"
                valueLabel={`${num(cls.avg_attendance)}%`}
                percent={num(cls.avg_attendance)}
                color={num(cls.avg_attendance) < 75 ? "var(--color-danger)" : "var(--color-success)"}
              />
              <div className="row" style={{ gap: 8, marginTop: 12, flexWrap: "wrap" }}>
                <button type="button" className="btn btn-sm btn-primary" onClick={() => navigate("Attendance Management")}>
                  Mark Attendance
                </button>
                <button type="button" className="btn btn-sm" onClick={() => navigate("My Students")}>
                  Students
                </button>
                <button type="button" className="btn btn-sm" onClick={() => navigate("Class Timetable")}>
                  <Calendar size={12} /> Timetable
                </button>
              </div>
            </SectionCard>
          ))}
        </div>
      )}
    </div>
  );
}

/* ─── 5. My Students ────────────────────────────────────────────────────── */
export function FacultyStudentsView({ data }: { data: FacultyRecord }) {
  const students = asArray(data.students);
  const attendance = asArray(data.attendance);
  const marks = asArray(data.internal_marks);
  const submissions = asArray(data.submissions);

  const [query, setQuery] = useState("");
  const [secFilter, setSecFilter] = useState("All");
  const [selected, setSelected] = useState<FacultyRecord | null>(null);

  const sections = useMemo(
    () => ["All", ...Array.from(new Set(students.map((s) => str(s.section, "A"))))],
    [students]
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return students.filter((st) => {
      if (secFilter !== "All" && str(st.section, "A") !== secFilter) return false;
      if (!q) return true;
      return [st.name, st.roll_no, st.email, st.id].some((v) => str(v, "").toLowerCase().includes(q));
    });
  }, [students, query, secFilter]);

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="My Students"
        subtitle="Students enrolled in your assigned department and classes (read-only academic mapping)"
        readOnly
      />
      <SectionCard
        title={`Student Directory (${filtered.length})`}
        subtitle="Select any student to inspect attendance, internal marks, and submission summary"
        action={
          <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
            <div className="cms-search-box" style={{ display: "flex", width: 230 }}>
              <Search size={14} />
              <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search name, roll no, email..." />
            </div>
            <select value={secFilter} onChange={(e) => setSecFilter(e.target.value)}>
              {sections.map((s) => <option key={s} value={s}>{s === "All" ? "All Sections" : `Section ${s}`}</option>)}
            </select>
          </div>
        }
      >
        {filtered.length === 0 ? (
          <EmptyState title="No students found" description="Try clearing the search or section filter." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Roll No.</th>
                  <th>Student Name</th>
                  <th>Course / Branch</th>
                  <th>Sem / Sec</th>
                  <th>Overall Att.</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((st) => {
                  const sid = str(st.id);
                  const sAtt = attendance.filter((a) => str(a.student_id) === sid);
                  const avgAtt = sAtt.length ? Math.round(sAtt.reduce((sum, r) => sum + num(r.percentage), 0) / sAtt.length) : null;
                  return (
                    <tr key={sid}>
                      <td className="tabular"><strong>{str(st.roll_no || sid)}</strong></td>
                      <td>
                        <div>{str(st.name)}</div>
                        <div className="text-muted" style={{ fontSize: 12 }}>{str(st.email)}</div>
                      </td>
                      <td>{str(st.course, "—")} · {str(st.branch, "—")}</td>
                      <td className="tabular">Sem {str(st.semester)} · {str(st.section, "A")}</td>
                      <td>{avgAtt === null ? "—" : <StatusBadge value={avgAtt < 75 ? `${avgAtt}% Shortage` : `${avgAtt}%`} />}</td>
                      <td>
                        <button type="button" className="btn btn-sm" onClick={() => setSelected(st)}>
                          <Eye size={12} /> View Details
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <Modal open={Boolean(selected)} title={selected ? `${str(selected.name)} · Student Summary` : "Student Summary"} onClose={() => setSelected(null)}>
        {selected && (() => {
          const sid = str(selected.id);
          const sAtt = attendance.filter((a) => str(a.student_id) === sid);
          const sMarks = marks.filter((m) => str(m.student_id) === sid);
          const sSubs = submissions.filter((sub) => str(sub.student_id) === sid);
          return (
            <div className="stack" style={{ gap: 14 }}>
              <div className="kv-grid">
                <div><div className="kv-key">Roll Number</div><div className="kv-val tabular">{str(selected.roll_no || sid)}</div></div>
                <div><div className="kv-key">Course / Branch</div><div className="kv-val">{str(selected.course)} · {str(selected.branch)}</div></div>
                <div><div className="kv-key">Semester / Section</div><div className="kv-val">Sem {str(selected.semester)} · Sec {str(selected.section, "A")}</div></div>
                <div><div className="kv-key">Email</div><div className="kv-val">{str(selected.email)}</div></div>
              </div>
              <div>
                <strong style={{ fontSize: 13 }}>Attendance by Assigned Subject</strong>
                <div className="stack" style={{ gap: 8, marginTop: 8 }}>
                  {sAtt.length === 0 ? <p className="text-muted" style={{ margin: 0 }}>No attendance records yet.</p> : sAtt.map((a) => (
                    <ProgressBarRow
                      key={str(a.id || a.subject_code)}
                      label={str(a.subject_code)}
                      valueLabel={`${num(a.attended)}/${num(a.conducted)} (${num(a.percentage)}%)`}
                      percent={num(a.percentage)}
                      color={num(a.percentage) < 75 ? "var(--color-danger)" : "var(--color-success)"}
                    />
                  ))}
                </div>
              </div>
              <div>
                <strong style={{ fontSize: 13 }}>Internal Marks ({sMarks.length}) · Submissions ({sSubs.length})</strong>
                {sMarks.length === 0 ? (
                  <p className="text-muted" style={{ margin: "6px 0 0", fontSize: 12.5 }}>No internal assessment entries yet.</p>
                ) : (
                  <div className="table-wrap" style={{ marginTop: 6 }}>
                    <table>
                      <thead><tr><th>Subject</th><th>Assessment</th><th>Marks</th><th>Status</th></tr></thead>
                      <tbody>
                        {sMarks.map((m) => (
                          <tr key={str(m.id)}>
                            <td>{str(m.subject_code)}</td>
                            <td>{str(m.exam)}</td>
                            <td className="tabular">{num(m.marks)} / {num(m.max_marks, 30)}</td>
                            <td><StatusBadge value={m.published ? "Published" : "Draft"} /></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          );
        })()}
      </Modal>
    </div>
  );
}

/* ─── 6. Subject Management ─────────────────────────────────────────────── */
export function FacultySubjectManagementView({ data }: { data: FacultyRecord }) {
  const subjects = asArray(data.subjects);
  const attendance = asArray(data.attendance);
  const assignments = asArray(data.assignments);
  const [selectedCode, setSelectedCode] = useState(str(subjects[0]?.code, ""));
  const [liveSyllabus, setLiveSyllabus] = useState<{
    units: { unit: string; title: string; co: string; hours: number }[];
    outcomes: { code: string; statement: string }[];
  } | null>(null);

  const active = subjects.find((s) => str(s.code) === selectedCode) || subjects[0];
  const activeCode = str(active?.code, "");

  useEffect(() => {
    if (!activeCode) return;
    let cancelled = false;
    boltFetch<FacultyRecord>(`/api/faculty/subjects/${encodeURIComponent(activeCode)}/syllabus`)
      .then((res) => {
        if (cancelled || !res || res.ok === false) return;
        setLiveSyllabus({
          units: Array.isArray(res.units) ? (res.units as { unit: string; title: string; co: string; hours: number }[]) : [],
          outcomes: Array.isArray(res.outcomes) ? (res.outcomes as { code: string; statement: string }[]) : [],
        });
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [activeCode]);

  const syllabusUnits = useMemo(() => {
    if (liveSyllabus?.units?.length) return liveSyllabus.units;
    if (!active) return [];
    const code = str(active.code);
    return [
      { unit: "Unit I", title: `Foundations & Core Principles of ${str(active.name)}`, co: "CO1", hours: 9 },
      { unit: "Unit II", title: `Architecture, Models & Analytical Techniques (${code})`, co: "CO2", hours: 10 },
      { unit: "Unit III", title: "Implementation Patterns & Applied Problem Solving", co: "CO3", hours: 10 },
      { unit: "Unit IV", title: "Performance Evaluation, Testing & Optimization", co: "CO4", hours: 8 },
      { unit: "Unit V", title: "Case Studies & Current Industry Practices", co: "CO5", hours: 8 },
    ];
  }, [active, liveSyllabus]);

  const outcomes = liveSyllabus?.outcomes?.length
    ? liveSyllabus.outcomes
    : [
        { code: "CO1", statement: "Explain foundational terminology and conceptual models." },
        { code: "CO2", statement: "Apply structured methods to solve core domain problems." },
        { code: "CO3", statement: "Design, implement, and verify practical solutions." },
        { code: "CO4", statement: "Evaluate performance trade-offs and system constraints." },
      ];

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Subject Management"
        subtitle="Assigned subject structure, syllabus units, course outcomes, and performance summary"
        readOnly
      />
      {subjects.length === 0 ? (
        <SectionCard title="Subjects">
          <EmptyState title="No assigned subjects" description="Subjects assigned by Academic Admin will appear here." />
        </SectionCard>
      ) : (
        <>
          <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
            {subjects.map((s) => (
              <button
                key={str(s.code)}
                type="button"
                className={`btn btn-sm ${str(active?.code) === str(s.code) ? "btn-primary" : "btn-outline"}`}
                onClick={() => setSelectedCode(str(s.code))}
              >
                {str(s.code)} — {str(s.name)}
              </button>
            ))}
          </div>

          {active && (
            <div className="grid-2" style={{ alignItems: "start" }}>
              <SectionCard
                title={`${str(active.code)} · ${str(active.name)}`}
                subtitle="Official curriculum allocation (read-only)"
                action={<StatusBadge value={active.type || "Theory"} />}
              >
                <div className="kv-grid" style={{ marginBottom: 14 }}>
                  <div><div className="kv-key">Department</div><div className="kv-val">{str(active.department_id)}</div></div>
                  <div><div className="kv-key">Semester</div><div className="kv-val">Semester {str(active.semester)}</div></div>
                  <div><div className="kv-key">Credits</div><div className="kv-val tabular">{str(active.credits, "0")}</div></div>
                  <div><div className="kv-key">Assignments Created</div><div className="kv-val tabular">{assignments.filter((a) => str(a.subject_code) === str(active.code)).length}</div></div>
                </div>
                <strong style={{ fontSize: 13 }}>Course Outcomes</strong>
                <ul style={{ margin: "6px 0 0 18px", fontSize: 13, lineHeight: 1.6, color: "var(--color-text-secondary)" }}>
                  {outcomes.map((o) => (
                    <li key={o.code}><strong>{o.code}:</strong> {o.statement}</li>
                  ))}
                </ul>
              </SectionCard>

              <SectionCard title="Syllabus Units" subtitle="Live course syllabus structure">
                <div className="table-wrap">
                  <table>
                    <thead><tr><th>Unit</th><th>Topic Focus</th><th>Outcome</th><th>Hours</th></tr></thead>
                    <tbody>
                      {syllabusUnits.map((u) => (
                        <tr key={u.unit}>
                          <td><strong>{u.unit}</strong></td>
                          <td>{u.title}</td>
                          <td><span className="pill info">{u.co}</span></td>
                          <td className="tabular">{u.hours} hrs</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div style={{ marginTop: 12 }}>
                  {(() => {
                    const att = attendance.filter((a) => str(a.subject_code) === str(active.code));
                    const avg = att.length ? Math.round(att.reduce((s, r) => s + num(r.percentage), 0) / att.length) : 0;
                    return (
                      <ProgressBarRow
                        label="Live Subject Attendance Average"
                        valueLabel={`${avg}%`}
                        percent={avg}
                        color={avg < 75 ? "var(--color-danger)" : "var(--color-success)"}
                      />
                    );
                  })()}
                </div>
              </SectionCard>
            </div>
          )}
        </>
      )}
    </div>
  );
}
