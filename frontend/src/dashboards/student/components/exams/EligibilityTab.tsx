"use client";

import React from "react";
import { Bell } from "lucide-react";
import { SectionCard, StatusBadge } from "@/components/ui/Primitives";
import { s } from "./examUtils";

interface Props {
  eligibility: Record<string, unknown>[];
  notifications: Record<string, unknown>[];
}

export default function EligibilityTab({ eligibility, notifications }: Props) {
  return (
    <div className="stack" style={{ gap: 16 }}>
      <SectionCard
        title="Subject-wise Examination Eligibility"
        subtitle="Computed strictly from approved Attendance records, verified Accountant fees, and official enrollment (students cannot override eligibility)"
      >
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Subject</th>
                <th>Type</th>
                <th>Attendance</th>
                <th>Fee Status (Accountant)</th>
                <th>Academic</th>
                <th>Final Status</th>
                <th>Reason / Contact Department</th>
              </tr>
            </thead>
            <tbody>
              {eligibility.map((e) => (
                <tr key={s(e.subject_code)}>
                  <td><strong>{s(e.subject_code)}</strong> · {s(e.subject_name)}</td>
                  <td><span className="badge">{s(e.subject_type)}</span></td>
                  <td className="tabular">{e.attendance_pct !== null ? `${s(e.attendance_pct)}%` : "—"} (min {s(e.min_required_pct)}%)</td>
                  <td><StatusBadge value={e.fee_status} /></td>
                  <td><StatusBadge value={e.academic_eligible ? "Eligible" : "Blocked"} /></td>
                  <td><StatusBadge value={e.status} /></td>
                  <td className="text-muted" style={{ fontSize: 12 }}>
                    <div>{s(e.reason)}</div>
                    <strong>Contact: {s(e.contact_dept)}</strong>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>

      <SectionCard title={`Official Examination Notifications (${notifications.length})`} subtitle="Published by Examination Controller">
        <div className="stack" style={{ gap: 10 }}>
          {notifications.map((n) => (
            <div key={s(n.id)} className="card" style={{ padding: 14, background: "var(--color-bg)" }}>
              <div className="row" style={{ marginBottom: 6 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <Bell size={15} color="var(--color-primary)" />
                  <strong style={{ fontSize: 14 }}>{s(n.title)}</strong>
                </div>
                <div className="row" style={{ gap: 6 }}>
                  <span className="badge">{s(n.exam_type)}</span>
                  <StatusBadge value={n.status} />
                </div>
              </div>
              <div className="text-muted" style={{ fontSize: 12.5, marginBottom: 6 }}>
                {s(n.course)} · Sem {s(n.semester)} · Registration: {s(n.reg_open)} to {s(n.reg_close)} · Exams: {s(n.exam_dates)}
              </div>
              <div style={{ fontSize: 13 }}>{s(n.instructions)}</div>
              <div className="text-muted" style={{ fontSize: 11.5, marginTop: 4 }}>Published by {s(n.published_by)} on {s(n.published_at)}</div>
            </div>
          ))}
        </div>
      </SectionCard>
    </div>
  );
}
