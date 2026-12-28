"use client";

import React, { useState } from "react";
import { Bell, CheckCircle2, ShieldCheck } from "lucide-react";
import { fmtMoney, SectionCard, StatusBadge } from "@/components/ui/Primitives";
import { s } from "./libraryUtils";

interface Props {
  noDues: Record<string, unknown>;
  announcements: Record<string, unknown>[];
  notifs: Record<string, unknown>[];
  busy: boolean;
  onRequestNoDues: (reason: string) => void;
}

export default function NoDuesTab({ noDues, announcements, notifs, busy, onRequestNoDues }: Props) {
  const [reason, setReason] = useState("End-of-semester library clearance verification.");

  return (
    <div className="grid-2" style={{ alignItems: "start" }}>
      <SectionCard
        title="Library No-Dues Clearance"
        subtitle="Official departmental clearance required for semester completion, TC, or graduation"
      >
        <div className="row" style={{ justifyContent: "space-between", marginBottom: 14 }}>
          <div>
            <div className="text-muted" style={{ fontSize: "0.78rem" }}>Current Clearance Status</div>
            <div style={{ marginTop: 4 }}>
              <StatusBadge value={noDues.status || "Not Cleared"} />
            </div>
          </div>
          {noDues.certificate_id ? (
            <div style={{ textAlign: "right" }}>
              <div className="text-muted" style={{ fontSize: "0.78rem" }}>Certificate No.</div>
              <strong className="tabular">{s(noDues.certificate_id)}</strong>
            </div>
          ) : null}
        </div>

        <div className="stack" style={{ gap: 8, marginBottom: 14, fontSize: "0.84rem" }}>
          <div className="row" style={{ justifyContent: "space-between" }}>
            <span className="text-muted">Unreturned Issued Books</span>
            <strong>{s(noDues.unreturned_books, "0")}</strong>
          </div>
          <div className="row" style={{ justifyContent: "space-between" }}>
            <span className="text-muted">Overdue Items</span>
            <strong>{s(noDues.overdue_books, "0")}</strong>
          </div>
          <div className="row" style={{ justifyContent: "space-between" }}>
            <span className="text-muted">Unpaid Library Fines / Charges</span>
            <strong>{fmtMoney(Number(noDues.unpaid_fines || 0))}</strong>
          </div>
          <div className="row" style={{ justifyContent: "space-between" }}>
            <span className="text-muted">Librarian Remarks</span>
            <span>{s(noDues.remarks)}</span>
          </div>
        </div>

        {Array.isArray(noDues.blockers) && noDues.blockers.length > 0 && (
          <div
            style={{
              padding: "10px 12px",
              borderRadius: 8,
              border: "1px solid rgba(197, 138, 36, 0.35)",
              background: "rgba(197, 138, 36, 0.08)",
              fontSize: "0.81rem",
              marginBottom: 14,
            }}
          >
            <strong>Clearance Blocked:</strong>
            <ul style={{ margin: "6px 0 0 18px" }}>
              {(noDues.blockers as string[]).map((b, i) => (
                <li key={i}>{b}</li>
              ))}
            </ul>
          </div>
        )}

        {s(noDues.status) === "Cleared" ? (
          <div
            style={{
              padding: "12px 14px",
              borderRadius: 8,
              border: "1px solid rgba(22, 132, 91, 0.35)",
              background: "rgba(22, 132, 91, 0.07)",
              fontSize: "0.84rem",
            }}
          >
            <div className="row" style={{ gap: 8, color: "var(--color-success)", fontWeight: 600 }}>
              <CheckCircle2 size={16} /> Library No-Dues Certified
            </div>
            <p className="text-muted" style={{ fontSize: "0.78rem", marginTop: 4 }}>
              Signed by {s(noDues.cleared_by, "Central Librarian")} · Ref {s(noDues.certificate_id)}
            </p>
          </div>
        ) : (
          <div className="stack" style={{ gap: 10 }}>
            <input
              className="input"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Purpose (e.g., Semester V No-Dues / Bonafide Clearance)"
            />
            <button
              type="button"
              className="btn primary"
              disabled={busy || !noDues.eligible_to_request}
              onClick={() => onRequestNoDues(reason)}
            >
              <ShieldCheck size={15} />{" "}
              {s(noDues.status) === "Requested"
                ? "Request Pending Librarian Review"
                : "Request Library No-Dues Clearance"}
            </button>
          </div>
        )}
      </SectionCard>

      <SectionCard title="Library Announcements & Alerts" subtitle="Hours, new arrivals, and real-time circulation alerts">
        <div className="stack" style={{ gap: 10 }}>
          {announcements.map((a) => (
            <div key={s(a.id)} className="card" style={{ padding: 12, border: "1px solid var(--border-subtle)" }}>
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 4 }}>
                <span className="pill info">{s(a.category)}</span>
                <span className="text-muted" style={{ fontSize: "0.75rem" }}>{s(a.published_at)}</span>
              </div>
              <strong style={{ fontSize: "0.88rem" }}>{s(a.title)}</strong>
              <p className="text-muted" style={{ fontSize: "0.8rem", marginTop: 4 }}>{s(a.body)}</p>
            </div>
          ))}
          {notifs.length > 0 && (
            <div style={{ paddingTop: 8, borderTop: "1px solid var(--border-subtle)" }}>
              <div className="row" style={{ gap: 6, marginBottom: 8, fontSize: "0.82rem", fontWeight: 600 }}>
                <Bell size={14} /> Recent Circulation Notifications
              </div>
              {notifs.map((n) => (
                <div key={s(n.id)} style={{ fontSize: "0.8rem", padding: "6px 0", borderBottom: "1px solid var(--border-subtle)" }}>
                  <strong>{s(n.title)}</strong> — <span className="text-muted">{s(n.message)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </SectionCard>
    </div>
  );
}
