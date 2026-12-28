"use client";

import React from "react";
import { RefreshCw } from "lucide-react";
import { SectionCard, StatusBadge } from "@/components/ui/Primitives";
import { s } from "./libraryUtils";

interface Props {
  issued: Record<string, unknown>[];
  renewals: Record<string, unknown>[];
  busy: boolean;
  onRenew: (issue: Record<string, unknown>) => void;
}

export default function IssuedTab({ issued, renewals, busy, onRenew }: Props) {
  return (
    <div className="stack" style={{ gap: 16 }}>
      <SectionCard
        title="Currently Issued Books"
        subtitle="Active loans issued against your library membership; renewal eligibility reflects live policy & reservation rules"
      >
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Book & Author</th>
                <th>Accession No.</th>
                <th>Issued</th>
                <th>Due Date</th>
                <th>Remaining</th>
                <th>Renewals</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {issued.map((iss) => {
                const rem = Number(iss.remaining_days || 0);
                return (
                  <tr key={s(iss.id)}>
                    <td>
                      <strong>{s(iss.title)}</strong>
                      <div className="text-muted" style={{ fontSize: "0.76rem" }}>{s(iss.author)} · {s(iss.shelf_location)}</div>
                    </td>
                    <td className="tabular">{s(iss.accession_no)}</td>
                    <td className="tabular">{s(iss.issue_date)}</td>
                    <td className="tabular">{s(iss.due_date)}</td>
                    <td className="tabular" style={{ color: rem <= 3 ? "var(--color-danger)" : "inherit", fontWeight: rem <= 3 ? 600 : 400 }}>
                      {rem < 0 ? `${Math.abs(rem)}d overdue` : rem === 0 ? "Due Today" : `${rem}d left`}
                    </td>
                    <td className="tabular">{s(iss.renewal_count, "0")} / {s(iss.max_renewals, "2")}</td>
                    <td><StatusBadge value={iss.due_status} /></td>
                    <td>
                      {iss.renewal_eligible ? (
                        <button type="button" className="btn primary sm" disabled={busy} onClick={() => onRenew(iss)}>
                          <RefreshCw size={13} /> Request Renewal
                        </button>
                      ) : (
                        <span className="text-muted" style={{ fontSize: "0.76rem" }}>
                          {s(iss.renewal_block_reason, "Not Eligible")}
                        </span>
                      )}
                    </td>
                  </tr>
                );
              })}
              {issued.length === 0 && (
                <tr><td colSpan={8} className="text-muted">No books are currently issued to your account.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </SectionCard>

      <SectionCard title="Renewal Requests" subtitle="Requests submitted to the Librarian for loan period extension">
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Request ID</th>
                <th>Book</th>
                <th>Current Due</th>
                <th>Proposed Due</th>
                <th>Status</th>
                <th>Librarian Remarks</th>
              </tr>
            </thead>
            <tbody>
              {renewals.map((r) => (
                <tr key={s(r.id)}>
                  <td className="tabular">{s(r.id)}</td>
                  <td><strong>{s(r.book_title)}</strong></td>
                  <td className="tabular">{s(r.previous_due_date)}</td>
                  <td className="tabular">{s(r.requested_due_date)}</td>
                  <td><StatusBadge value={r.status} /></td>
                  <td className="text-muted">{s(r.librarian_remarks)}</td>
                </tr>
              ))}
              {renewals.length === 0 && (
                <tr><td colSpan={6} className="text-muted">No renewal requests submitted yet.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </SectionCard>
    </div>
  );
}
