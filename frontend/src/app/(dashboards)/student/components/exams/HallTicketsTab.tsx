"use client";

import React from "react";
import { Building2, Download, Lock, Printer } from "lucide-react";
import { SectionCard, StatusBadge } from "@/components/ui/Primitives";
import { s } from "./examUtils";

interface Props {
  hallTickets: Record<string, unknown>[];
  seating: Record<string, unknown>[];
  onView: (ticket: Record<string, unknown>) => void;
}

export default function HallTicketsTab({ hallTickets, seating, onView }: Props) {
  function downloadHallTicketTxt(ht: Record<string, unknown>) {
    if (ht.status !== "Published") return;
    const stu = (ht.student || {}) as Record<string, unknown>;
    const regSubjs = Array.isArray(ht.registered_subjects) ? (ht.registered_subjects as Record<string, unknown>[]) : [];
    const lines = [
      "OFFICIAL EXAMINATION HALL TICKET — CAMPUS MANAGEMENT SYSTEM",
      `Hall Ticket ID: ${s(ht.id)}`,
      `Session: ${s(ht.session_name)} (Sem ${s(ht.semester)})`,
      `Student: ${s(stu.name)} | Roll No: ${s(stu.roll_no)} | Reg No: ${s(stu.reg_no)}`,
      `Programme: ${s(stu.course)} – ${s(stu.branch)}`,
      `Centre: ${s(ht.centre)} | Exam Dates: ${s(ht.exam_dates)}`,
      "",
      "REGISTERED SUBJECTS:",
      ...regSubjs.map((r) => `- ${s(r.subject_code)}: ${s(r.subject_name)} [${s(r.status)}]`),
      "",
      `Instructions: ${s(ht.instructions)}`,
    ];
    const blob = new Blob([lines.join("\n")], { type: "text/plain;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${s(ht.id)}_${s(stu.roll_no)}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <SectionCard title="Hall Ticket Management" subtitle="Only officially published hall tickets by Examination Controller can be downloaded or printed">
        {hallTickets.map((ht) => {
          const stu = (ht.student || {}) as Record<string, unknown>;
          const isPublished = ht.status === "Published";
          return (
            <div key={s(ht.id)} className="card" style={{ padding: 16, background: "var(--color-bg)" }}>
              <div className="row" style={{ marginBottom: 10 }}>
                <div>
                  <strong style={{ fontSize: 15 }}>{s(ht.session_name)} · {s(ht.id)}</strong>
                  <div className="text-muted" style={{ fontSize: 12.5 }}>
                    {s(stu.name)} · Roll {s(stu.roll_no)} · {s(stu.course)} – {s(stu.branch)} (Sem {s(stu.semester)})
                  </div>
                </div>
                <StatusBadge value={ht.status} />
              </div>

              {!isPublished && ht.block_reason ? (
                <div className="alert alert-err" style={{ marginBottom: 12 }}>
                  <Lock size={15} />
                  <span>
                    <strong>Hall Ticket Unavailable:</strong> {s(ht.block_reason)} — Contact: <strong>{s(ht.responsible_dept, "Examination Cell")}</strong>
                  </span>
                </div>
              ) : null}

              <div className="kv-grid" style={{ marginBottom: 12 }}>
                <div><div className="kv-key">Examination Centre</div><div className="kv-val">{s(ht.centre)}</div></div>
                <div><div className="kv-key">Examination Dates</div><div className="kv-val">{s(ht.exam_dates)}</div></div>
              </div>

              <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
                <button type="button" className="btn btn-sm btn-outline" onClick={() => onView(ht)}>
                  View Details
                </button>
                <button type="button" className="btn btn-sm btn-primary" disabled={!isPublished} onClick={() => downloadHallTicketTxt(ht)}>
                  <Download size={13} /> Download Hall Ticket
                </button>
                <button type="button" className="btn btn-sm btn-outline" disabled={!isPublished} onClick={() => window.print()}>
                  <Printer size={13} /> Print
                </button>
              </div>
            </div>
          );
        })}
      </SectionCard>

      <SectionCard title="Published Seating Arrangement" subtitle="Your own seat, bench, floor & room assignments published by Examination Controller">
        {seating.length === 0 ? (
          <p className="text-muted" style={{ margin: 0 }}>Seating arrangement not yet published.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Exam Date</th>
                  <th>Subject</th>
                  <th>Centre & Block</th>
                  <th>Floor / Room</th>
                  <th>Seat & Bench</th>
                  <th>Reporting Instructions</th>
                </tr>
              </thead>
              <tbody>
                {seating.map((st) => (
                  <tr key={s(st.id)}>
                    <td className="tabular">{s(st.date)}</td>
                    <td><strong>{s(st.subject_code)}</strong> · {s(st.subject_name)}</td>
                    <td><Building2 size={12} /> {s(st.centre)} · {s(st.block)}</td>
                    <td>{s(st.floor)} · <strong>{s(st.room_no)}</strong></td>
                    <td><strong>{s(st.seat_no)}</strong> ({s(st.bench)})</td>
                    <td className="text-muted">{s(st.reporting_instructions)}</td>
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
