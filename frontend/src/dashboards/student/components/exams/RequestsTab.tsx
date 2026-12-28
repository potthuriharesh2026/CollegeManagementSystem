"use client";

import React, { useState } from "react";
import { HelpCircle } from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { SectionCard, StatusBadge } from "@/components/ui/Primitives";
import { s } from "./examUtils";

interface Props {
  history: Record<string, unknown>[];
  grievances: Record<string, unknown>[];
  onUpdated: (msg: string) => void;
  onError: (msg: string) => void;
}

const GRIEVANCE_CATEGORIES = [
  "Registration Issue",
  "Eligibility Discrepancy",
  "Subject Selection Correction",
  "Fee Payment Issue",
  "Hall-Ticket Error / Reissue",
  "Identity / Name Correction",
  "Timetable Issue",
  "Seating Discrepancy",
  "Exam Attendance Discrepancy",
  "Result Discrepancy",
  "Revaluation Enquiry",
];

export default function RequestsTab({ history, grievances, onUpdated, onError }: Props) {
  const [grvCat, setGrvCat] = useState(GRIEVANCE_CATEGORIES[0]);
  const [grvSubj, setGrvSubj] = useState("");
  const [grvDesc, setGrvDesc] = useState("");
  const [busy, setBusy] = useState(false);

  async function submitGrievance(e: React.FormEvent) {
    e.preventDefault();
    if (grvDesc.trim().length < 10) {
      onError("Provide at least 10 characters explaining your request.");
      return;
    }
    setBusy(true);
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/exams/requests", {
        method: "POST",
        body: JSON.stringify({ category: grvCat, subject_code: grvSubj, description: grvDesc.trim() }),
      });
      setGrvDesc("");
      setGrvSubj("");
      onUpdated(res.message || "Grievance submitted.");
    } catch (err) {
      onError(err instanceof Error ? err.message : "Failed to submit request.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <SectionCard title="Past Examination History (Read-Only)" subtitle="Historical registrations, hall tickets & published results">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Session & Year</th>
                <th>Semester</th>
                <th>Subject</th>
                <th>Exam Date</th>
                <th>Attendance</th>
                <th>Marks / Grade</th>
                <th>Result Status</th>
              </tr>
            </thead>
            <tbody>
              {history.map((h) => (
                <tr key={s(h.id)}>
                  <td>{s(h.session)} ({s(h.academic_year)})</td>
                  <td>Sem {s(h.semester)}</td>
                  <td><strong>{s(h.subject_code)}</strong> · {s(h.subject_name)}</td>
                  <td className="tabular">{s(h.exam_date)}</td>
                  <td><StatusBadge value={h.participation} /></td>
                  <td className="tabular">{s(h.marks)}/{s(h.max_marks)} ({s(h.grade)})</td>
                  <td><StatusBadge value={h.result_status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>

      <SectionCard title={`Examination Requests & Grievances (${grievances.length})`} subtitle="Routed to Examination Controller or Accounts Department">
        <form onSubmit={submitGrievance} className="card stack" style={{ padding: 14, background: "var(--color-bg)", marginBottom: 14 }}>
          <div className="form-grid">
            <div className="field">
              <label>Category</label>
              <select value={grvCat} onChange={(e) => setGrvCat(e.target.value)}>
                {GRIEVANCE_CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
            <div className="field">
              <label>Subject Code (Optional)</label>
              <input value={grvSubj} onChange={(e) => setGrvSubj(e.target.value)} placeholder="e.g. CS501" />
            </div>
          </div>
          <div className="field">
            <label>Description</label>
            <textarea rows={2} value={grvDesc} onChange={(e) => setGrvDesc(e.target.value)} placeholder="Describe your examination issue (min 10 chars)..." required />
          </div>
          <div className="row" style={{ justifyContent: "flex-end" }}>
            <button type="submit" className="btn btn-sm btn-primary" disabled={busy}>
              <HelpCircle size={13} /> Submit Examination Request
            </button>
          </div>
        </form>

        {grievances.length > 0 && (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Category</th>
                  <th>Subject</th>
                  <th>Assigned Department</th>
                  <th>Status</th>
                  <th>Response</th>
                </tr>
              </thead>
              <tbody>
                {grievances.map((g) => (
                  <tr key={s(g.id)}>
                    <td><strong>{s(g.id)}</strong></td>
                    <td>{s(g.category)}</td>
                    <td>{s(g.subject_code)}</td>
                    <td>{s(g.assigned_department)}</td>
                    <td><StatusBadge value={g.status} /></td>
                    <td className="text-muted">{s(g.response)}</td>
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
