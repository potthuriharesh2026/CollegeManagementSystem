"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Save, RotateCcw } from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { SectionCard, StatusBadge } from "@/components/ui/Primitives";

interface Props {
  data: Record<string, unknown>;
  onUpdated: (msg: string) => void;
}

interface Sheet {
  marked: boolean;
  locked: boolean;
  marks: Record<string, string>;
}

const PERIODS = [
  "08:00-09:00",
  "09:00-10:00",
  "10:00-11:00",
  "11:00-12:00",
  "13:00-14:00",
  "14:00-15:00",
  "15:00-16:00",
];

export default function FacultyAttendance({ data, onUpdated }: Props) {
  const subjects = (Array.isArray(data.subjects) ? data.subjects : []) as Record<string, unknown>[];
  const students = (Array.isArray(data.students) ? data.students : []) as Record<string, unknown>[];
  const timetable = (Array.isArray(data.timetable) ? data.timetable : []) as Record<string, unknown>[];

  const [subject, setSubject] = useState(String(subjects[0]?.code || ""));
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10) || "2026-12-24");
  const [period, setPeriod] = useState("09:00-10:00");
  const [rendered, setRendered] = useState(false);
  const [sheet, setSheet] = useState<Sheet>({ marked: false, locked: false, marks: {} });
  const [present, setPresent] = useState<Record<string, boolean>>({});
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState("");

  const subjectName = useMemo(() => {
    const s = subjects.find((x) => String(x.code) === subject);
    return s ? String(s.name) : subject;
  }, [subjects, subject]);

  // Prefill period from the timetable slot for the selected subject.
  useEffect(() => {
    const slot = timetable.find((t) => String(t.subject_code) === subject);
    if (slot?.period) setPeriod(String(slot.period));
  }, [subject, timetable]);

  const loadSheet = useCallback(async () => {
    if (!subject || !date || !period) return;
    setLoading(true);
    setErr("");
    try {
      const res = await boltFetch<{ ok: boolean; marked: boolean; locked: boolean; marks: Record<string, string>; error?: string }>(
        `/api/faculty/attendance?subject_code=${encodeURIComponent(subject)}&date=${encodeURIComponent(date)}&period=${encodeURIComponent(period)}`
      );
      setSheet({ marked: Boolean(res.marked), locked: Boolean(res.locked), marks: res.marks || {} });
      const next: Record<string, boolean> = {};
      for (const st of students) {
        const id = String(st.id);
        const saved = res.marks?.[id];
        next[id] = saved ? saved === "Present" : true;
      }
      setPresent(next);
      setRendered(true);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not load saved attendance.");
      setSheet({ marked: false, locked: false, marks: {} });
    } finally {
      setLoading(false);
    }
  }, [subject, date, period, students]);

  useEffect(() => {
    // Reopen the saved sheet whenever the selected subject, date or period changes.
    setRendered(false);
    loadSheet();
  }, [loadSheet]);

  async function save() {
    if (!subject || !date || !period) return;
    if (sheet.locked) {
      setErr("This period is locked (>48h). Use an Attendance Correction request.");
      return;
    }
    setSaving(true);
    setErr("");
    try {
      for (const st of students) {
        const id = String(st.id);
        await boltFetch("/api/faculty/attendance/mark", {
          method: "POST",
          body: JSON.stringify({
            student_id: id,
            subject_code: subject,
            present: Boolean(present[id]),
            date,
            period,
          }),
        });
      }
      onUpdated(`Attendance saved for ${subject} on ${date} (${period}).`);
      await loadSheet();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not save attendance.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <SectionCard
      title="Attendance Register"
      subtitle="Saved marks load when the period changes. Saving unchanged keeps absentees absent."
      action={
        <div className="row" style={{ gap: 8 }}>
          {sheet.marked && <span className="badge">Already marked</span>}
          {sheet.locked && <StatusBadge value="Locked" />}
        </div>
      }
    >
      {err && <div className="alert alert-err" style={{ marginBottom: 12 }}>{err}</div>}

      <div className="form-grid" style={{ marginBottom: 14 }}>
        <div className="field">
          <label>Assigned Subject</label>
          <select value={subject} onChange={(e) => setSubject(e.target.value)}>
            {subjects.map((s) => (
              <option key={String(s.code)} value={String(s.code)}>
                {String(s.code)} – {String(s.name)}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label>Date</label>
          <input type="date" value={date} onChange={(e) => setDate(e.target.value)} />
        </div>
        <div className="field">
          <label>Period</label>
          <select value={period} onChange={(e) => setPeriod(e.target.value)}>
            {Array.from(new Set([period, ...PERIODS])).map((p) => (
              <option key={p} value={p}>{p}</option>
            ))}
          </select>
        </div>
        <div className="field" style={{ justifyContent: "flex-end" }}>
          <button type="button" className="btn btn-sm" onClick={loadSheet} disabled={loading}>
            <RotateCcw size={13} /> {loading ? "Loading..." : "Reload Saved Sheet"}
          </button>
        </div>
      </div>

      {students.length === 0 ? (
        <p className="text-muted" style={{ margin: 0 }}>No assigned students found for your department.</p>
      ) : (
        <>
          <div className="text-muted" style={{ fontSize: 12.5, marginBottom: 10 }}>
            {subject} – {subjectName} · {date} · {period}
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Roll No.</th>
                  <th>Student</th>
                  <th>Saved Status</th>
                  <th style={{ textAlign: "right" }}>Mark</th>
                </tr>
              </thead>
              <tbody>
                {students.map((st) => {
                  const id = String(st.id);
                  const saved = sheet.marks[id];
                  return (
                    <tr key={id}>
                      <td className="tabular">{String(st.roll_no || id)}</td>
                      <td>{String(st.name || id)}</td>
                      <td>{saved ? <StatusBadge value={saved} /> : <span className="text-muted">Not marked</span>}</td>
                      <td style={{ textAlign: "right" }}>
                        <select
                          value={present[id] === false ? "false" : "true"}
                          disabled={sheet.locked || saving}
                          onChange={(e) => setPresent((p) => ({ ...p, [id]: e.target.value === "true" }))}
                          aria-label={`Attendance for ${String(st.name || id)}`}
                        >
                          <option value="true">Present</option>
                          <option value="false">Absent</option>
                        </select>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <div className="row" style={{ justifyContent: "flex-end", marginTop: 12 }}>
            <button
              type="button"
              className="btn btn-primary"
              onClick={save}
              disabled={saving || loading || sheet.locked || !rendered}
            >
              <Save size={14} /> {saving ? "Saving..." : sheet.locked ? "Locked" : "Save Attendance"}
            </button>
          </div>
        </>
      )}
    </SectionCard>
  );
}
