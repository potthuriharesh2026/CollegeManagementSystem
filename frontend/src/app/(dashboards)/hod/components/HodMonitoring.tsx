"use client";

import React, { useMemo, useState } from "react";
import { AlertTriangle, Award, ClipboardCheck, FileText, GraduationCap } from "lucide-react";
import { KpiCard, ProgressBarRow, SectionCard, StatusBadge } from "@/components/ui/Primitives";
import {
  asArray,
  csvDownload,
  EmptyState,
  ExportButtons,
  FacultyRecord,
  num,
  PageHeader,
  PendingApiBanner,
  str,
} from "@/app/(dashboards)/faculty/components/FacultyShared";

/* ─── Attendance Monitoring & Reports ───────────────────────────────────── */
export function HodAttendanceView({ data, isReport }: { data: FacultyRecord; isReport?: boolean }) {
  const attendance = asArray(data.attendance);
  const subjects = asArray(data.subjects);
  const [subj, setSubj] = useState("All");
  const [onlyShortage, setOnlyShortage] = useState(false);

  const filtered = useMemo(
    () => attendance.filter((a) => {
      if (subj !== "All" && str(a.subject_code) !== subj) return false;
      if (onlyShortage && !a.shortage) return false;
      return true;
    }),
    [attendance, subj, onlyShortage]
  );

  const shortageCount = attendance.filter((a) => a.shortage).length;

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title={isReport ? "Attendance Reports" : "Attendance Monitoring"}
        subtitle="Department-wide attendance compliance against the 75% institutional requirement"
        action={
          <ExportButtons
            onCsv={() => csvDownload("hod_attendance_report.csv", ["Student", "Subject", "Attended", "Conducted", "Percentage", "Shortage"], filtered.map((a) => [str(a.student_id), str(a.subject_code), num(a.attended), num(a.conducted), num(a.percentage), a.shortage ? "Yes" : "No"]))}
            onPrint={() => window.print()}
          />
        }
      />
      <div className="kpi-grid">
        <KpiCard label="Records Tracked" value={attendance.length} sub="Student-subject rows" icon={<ClipboardCheck size={16} />} />
        <KpiCard label="Shortage Alerts (<75%)" value={shortageCount} sub="Require follow-up" icon={<AlertTriangle size={16} />} tone={shortageCount > 0 ? "danger" : "success"} />
      </div>
      <SectionCard
        title={`Attendance Ledger (${filtered.length})`}
        action={
          <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
            <label className="row" style={{ gap: 6, fontSize: 13 }}>
              <input type="checkbox" checked={onlyShortage} onChange={(e) => setOnlyShortage(e.target.checked)} /> Shortage only
            </label>
            <select value={subj} onChange={(e) => setSubj(e.target.value)}>
              <option value="All">All Subjects</option>
              {subjects.map((s) => <option key={str(s.code)} value={str(s.code)}>{str(s.code)}</option>)}
            </select>
          </div>
        }
      >
        {filtered.length === 0 ? (
          <EmptyState title="No records match" description="Adjust filters to view department attendance." />
        ) : (
          <div className="stack" style={{ gap: 10 }}>
            {filtered.map((a) => (
              <ProgressBarRow
                key={str(a.id || `${a.student_id}-${a.subject_code}`)}
                label={`${str(a.student_id)} · ${str(a.subject_code)}`}
                valueLabel={`${num(a.attended)}/${num(a.conducted)} (${num(a.percentage)}%)`}
                percent={num(a.percentage)}
                color={a.shortage ? "var(--color-danger)" : "var(--color-success)"}
              />
            ))}
          </div>
        )}
      </SectionCard>
    </div>
  );
}

/* ─── Assignment & Assessment Monitoring ────────────────────────────────── */
export function HodAssignmentsView({ data }: { data: FacultyRecord }) {
  const assignments = asArray(data.assignments);
  const submissions = asArray(data.submissions);

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Assignment and Assessment Monitoring" subtitle="Department assignment progress and evaluation completion" readOnly />
      <div className="kpi-grid">
        <KpiCard label="Assignments" value={assignments.length} sub="Published by faculty" icon={<FileText size={16} />} />
        <KpiCard label="Submissions" value={submissions.length} sub="Total student submissions" icon={<ClipboardCheck size={16} />} />
        <KpiCard label="Pending Evaluations" value={submissions.filter((s) => s.marks === null || s.marks === undefined).length} sub="Awaiting grading" icon={<AlertTriangle size={16} />} />
      </div>
      <SectionCard title="Assignments Overview">
        {assignments.length === 0 ? <EmptyState title="No assignments" description="Assignments published by department faculty will appear here." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Title</th><th>Subject</th><th>Due Date</th><th>Max Marks</th><th>Submissions</th><th>Status</th></tr></thead>
              <tbody>
                {assignments.map((a) => (
                  <tr key={str(a.id)}>
                    <td><strong>{str(a.title)}</strong></td>
                    <td>{str(a.subject_code)}</td>
                    <td className="tabular">{str(a.due_date)}</td>
                    <td className="tabular">{str(a.max_marks)}</td>
                    <td className="tabular">{submissions.filter((s) => str(s.assignment_id) === str(a.id)).length}</td>
                    <td><StatusBadge value={a.status || "Active"} /></td>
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

/* ─── Internal Marks Monitoring ─────────────────────────────────────────── */
export function HodMarksView({ data }: { data: FacultyRecord }) {
  const marks = asArray(data.internal_marks);
  const [subj, setSubj] = useState("All");
  const codes = Array.from(new Set(marks.map((m) => str(m.subject_code))));
  const filtered = marks.filter((m) => subj === "All" || str(m.subject_code) === subj);

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Internal Marks Monitoring"
        subtitle="Track faculty marks submission and publication readiness"
        readOnly
        action={<ExportButtons onCsv={() => csvDownload("hod_internal_marks.csv", ["Student", "Subject", "Exam", "Marks", "Max", "Published"], filtered.map((m) => [str(m.student_id), str(m.subject_code), str(m.exam), num(m.marks), num(m.max_marks, 30), m.published ? "Yes" : "Draft"]))} />}
      />
      <SectionCard
        title={`Marks Entries (${filtered.length})`}
        action={
          <select value={subj} onChange={(e) => setSubj(e.target.value)}>
            <option value="All">All Subjects</option>
            {codes.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        }
      >
        {filtered.length === 0 ? <EmptyState title="No marks recorded" description="Faculty internal mark entries appear here once submitted." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Student</th><th>Subject</th><th>Assessment</th><th>Marks</th><th>Status</th></tr></thead>
              <tbody>
                {filtered.map((m) => (
                  <tr key={str(m.id)}>
                    <td className="tabular">{str(m.student_id)}</td>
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
      </SectionCard>
    </div>
  );
}

/* ─── Examination Readiness ─────────────────────────────────────────────── */
export function HodExamReadinessView({ data }: { data: FacultyRecord }) {
  const exams = asArray(data.exams);
  const attendance = asArray(data.attendance);
  const marks = asArray(data.internal_marks);
  const eligible = attendance.filter((a) => !a.shortage).length;
  const pubMarks = marks.filter((m) => m.published).length;

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Examination Readiness" subtitle="Department attendance compliance, internal marks publication, and upcoming exams" readOnly />
      <div className="kpi-grid">
        <KpiCard label="Upcoming Exams" value={exams.length} sub="Scheduled by Exam Cell" icon={<GraduationCap size={16} />} />
        <KpiCard label="Attendance Eligible Rows" value={`${eligible}/${attendance.length}`} sub=">= 75% requirement" icon={<ClipboardCheck size={16} />} />
        <KpiCard label="Published Internal Marks" value={`${pubMarks}/${marks.length}`} sub="Submitted to Exam Cell" icon={<Award size={16} />} />
      </div>
      <SectionCard title="Upcoming Examinations">
        {exams.length === 0 ? <EmptyState title="No exams scheduled" description="Exam Controller schedules appear here." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Exam</th><th>Subject</th><th>Date</th><th>Room</th></tr></thead>
              <tbody>
                {exams.map((ex, i) => (
                  <tr key={str(ex.id, String(i))}>
                    <td><strong>{str(ex.name || ex.title || ex.id)}</strong></td>
                    <td>{str(ex.subject_code)}</td>
                    <td className="tabular">{str(ex.date)}</td>
                    <td>{str(ex.room)}</td>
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

/* ─── Academic Performance & Backlog Monitoring ─────────────────────────── */
export function HodResultsView({ data, backlogOnly }: { data: FacultyRecord; backlogOnly?: boolean }) {
  const results = asArray(data.results);
  const rows = backlogOnly
    ? results.filter((r) => num(r.backlogs) > 0 || str(r.status).toLowerCase().includes("fail") || str(r.status).toLowerCase().includes("backlog"))
    : results;

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title={backlogOnly ? "Backlog Monitoring" : "Student Academic Performance"}
        subtitle={backlogOnly ? "Students with active backlogs requiring academic support" : "Published semester results summary"}
        readOnly
      />
      <SectionCard title={backlogOnly ? `Backlog Records (${rows.length})` : `Published Results (${rows.length})`}>
        {rows.length === 0 ? (
          <EmptyState title={backlogOnly ? "No backlogs recorded" : "No published results"} description={backlogOnly ? "Zero department backlog records found." : "Results appear after Examination Controller publication."} />
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Student</th><th>Semester</th><th>SGPA</th><th>CGPA</th><th>Backlogs</th><th>Status</th></tr></thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={str(r.id, String(i))}>
                    <td className="tabular">{str(r.student_id)}</td>
                    <td className="tabular">Sem {str(r.semester)}</td>
                    <td className="tabular">{str(r.sgpa)}</td>
                    <td className="tabular">{str(r.cgpa)}</td>
                    <td className="tabular">{str(r.backlogs, "0")}</td>
                    <td><StatusBadge value={r.status || "Published"} /></td>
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

/* ─── Student Mentoring Monitoring ──────────────────────────────────────── */
export function HodMentoringView({ data }: { data: FacultyRecord }) {
  const attendance = asArray(data.attendance).filter((a) => a.shortage);
  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Student Mentoring" subtitle="Department-level monitoring of students needing academic attention" badge="API Pending" />
      <PendingApiBanner endpoints={["GET /api/hod/mentoring"]} note="Attendance shortage flags load live; mentoring meeting logs await the mentoring API." />
      <SectionCard title={`Students Below 75% Attendance (${attendance.length})`}>
        {attendance.length === 0 ? <EmptyState title="All students on track" description="No attendance shortage alerts flagged." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Student</th><th>Subject</th><th>Attended / Conducted</th><th>Percentage</th><th>Action Needed</th></tr></thead>
              <tbody>
                {attendance.map((a) => (
                  <tr key={str(a.id || `${a.student_id}-${a.subject_code}`)}>
                    <td className="tabular">{str(a.student_id)}</td>
                    <td>{str(a.subject_code)}</td>
                    <td className="tabular">{num(a.attended)} / {num(a.conducted)}</td>
                    <td className="tabular">{num(a.percentage)}%</td>
                    <td><StatusBadge value="Attention Required" /></td>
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
