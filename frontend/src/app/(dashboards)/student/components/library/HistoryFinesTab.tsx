"use client";

import React, { useMemo, useState } from "react";
import { CreditCard, Wallet } from "lucide-react";
import { fmtMoney, SectionCard, StatusBadge } from "@/components/ui/Primitives";
import { s } from "./libraryUtils";

interface Props {
  feeInvoices: Record<string, unknown>[];
  fineRecords: Record<string, unknown>[];
  feeTxns: Record<string, unknown>[];
  history: Record<string, unknown>[];
  onOpenFees: () => void;
  onPayInvoice: (invoice: Record<string, unknown>) => void;
  onOpenReceipt: (txnId: string) => void;
}

export default function HistoryFinesTab({
  feeInvoices,
  fineRecords,
  feeTxns,
  history,
  onOpenFees,
  onPayInvoice,
  onOpenReceipt,
}: Props) {
  const [histType, setHistType] = useState("All");
  const [histYear, setHistYear] = useState("All");

  const filteredHistory = useMemo(() => {
    return history.filter((h) => {
      if (histType !== "All" && s(h.transaction_type) !== histType) return false;
      if (histYear !== "All" && s(h.academic_year) !== histYear) return false;
      return true;
    });
  }, [history, histType, histYear]);

  const unpaidInvoices = feeInvoices.filter((f) => f.status !== "Paid");

  return (
    <div className="stack" style={{ gap: 16 }}>
      <SectionCard
        title="Library Fines & Charges (Connected to Accounts)"
        subtitle="Overdue, lost, or damaged charges billed by the Librarian and settled via the central payment system"
        action={
          <button type="button" className="btn outline sm" onClick={onOpenFees}>
            <Wallet size={14} /> Open Fees & Payments
          </button>
        }
      >
        {unpaidInvoices.length > 0 && (
          <div className="stack" style={{ gap: 8, marginBottom: 14 }}>
            {unpaidInvoices.map((inv) => {
              const rem = Number(inv.amount || 0) - Number(inv.paid || 0);
              return (
                <div
                  key={s(inv.id)}
                  className="row"
                  style={{
                    padding: "12px 14px",
                    borderRadius: 8,
                    border: "1px solid rgba(196,71,71,0.35)",
                    background: "rgba(196,71,71,0.05)",
                    justifyContent: "space-between",
                  }}
                >
                  <div>
                    <strong>{s(inv.head)}</strong>
                    <div className="text-muted" style={{ fontSize: "0.78rem" }}>
                      Invoice {s(inv.id)} · Due {s(inv.due_date)} · Balance: <strong>{fmtMoney(rem)}</strong>
                    </div>
                  </div>
                  <button type="button" className="btn primary sm" onClick={() => onPayInvoice(inv)}>
                    <CreditCard size={14} /> Pay {fmtMoney(rem)}
                  </button>
                </div>
              );
            })}
          </div>
        )}

        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Fine ID</th>
                <th>Book</th>
                <th>Reason</th>
                <th>Amount</th>
                <th>Status</th>
                <th>Receipt</th>
                <th>Remarks</th>
              </tr>
            </thead>
            <tbody>
              {fineRecords.map((f) => {
                const matchTxn = feeTxns.find((t) => t.receipt_no === f.receipt_no || (f.fee_id && t.fee_id === f.fee_id && t.status === "Verified"));
                return (
                  <tr key={s(f.id)}>
                    <td className="tabular">{s(f.id)}</td>
                    <td><strong>{s(f.book_title)}</strong></td>
                    <td>{s(f.fine_type)}</td>
                    <td className="tabular">{fmtMoney(Number(f.amount || 0))}</td>
                    <td><StatusBadge value={f.status} /></td>
                    <td className="tabular">
                      {matchTxn ? (
                        <button type="button" className="btn ghost sm" onClick={() => onOpenReceipt(s(matchTxn.id))}>
                          {s(f.receipt_no)}
                        </button>
                      ) : (
                        s(f.receipt_no)
                      )}
                    </td>
                    <td className="text-muted">{s(f.remarks)}</td>
                  </tr>
                );
              })}
              {fineRecords.length === 0 && (
                <tr><td colSpan={7} className="text-muted">No library fines recorded.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </SectionCard>

      <SectionCard
        title="Borrowing History"
        subtitle="Complete chronological log of your library issues, renewals, and verified returns"
        action={
          <div className="row" style={{ gap: 8 }}>
            <select className="input" style={{ width: 140 }} value={histType} onChange={(e) => setHistType(e.target.value)}>
              <option value="All">All Actions</option>
              <option value="Issue">Issue</option>
              <option value="Return">Return</option>
              <option value="Renewal">Renewal</option>
            </select>
            <select className="input" style={{ width: 130 }} value={histYear} onChange={(e) => setHistYear(e.target.value)}>
              <option value="All">All Years</option>
              <option value="2026-27">2026-27</option>
              <option value="2025-26">2025-26</option>
            </select>
          </div>
        }
      >
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Date</th>
                <th>Type</th>
                <th>Book Title</th>
                <th>Accession No.</th>
                <th>Academic Year</th>
                <th>Due Date</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {filteredHistory.map((h) => (
                <tr key={s(h.id)}>
                  <td className="tabular">{s(h.date)}</td>
                  <td><span className="pill info">{s(h.transaction_type)}</span></td>
                  <td><strong>{s(h.title)}</strong></td>
                  <td className="tabular">{s(h.accession_no)}</td>
                  <td className="tabular">{s(h.academic_year)}</td>
                  <td className="tabular">{s(h.due_date)}</td>
                  <td><StatusBadge value={h.status} /></td>
                </tr>
              ))}
              {filteredHistory.length === 0 && (
                <tr><td colSpan={7} className="text-muted">No borrowing history for selected filters.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </SectionCard>
    </div>
  );
}
