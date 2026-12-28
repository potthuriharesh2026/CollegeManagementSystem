"use client";

import React, { useState } from "react";
import {
  AlertTriangle,
  BookMarked,
  BookOpen,
  Clock,
  ExternalLink,
  FileCheck2,
  Globe,
  History,
  Search,
  ShieldCheck,
  Wallet,
} from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { fmtMoney, KpiCard, Modal, StatusBadge } from "@/components/ui/Primitives";
import { s } from "./library/libraryUtils";
import CatalogueTab from "./library/CatalogueTab";
import IssuedTab from "./library/IssuedTab";
import ReservationsTab from "./library/ReservationsTab";
import HistoryFinesTab from "./library/HistoryFinesTab";
import DigitalTab from "./library/DigitalTab";
import NoDuesTab from "./library/NoDuesTab";

interface StudentLibraryProps {
  data: Record<string, unknown>;
  onUpdated: (msg: string) => void;
  navigate: (mod: string) => void;
}

type LibTab = "catalogue" | "issued" | "reservations" | "history_fines" | "digital" | "no_dues";

export default function StudentLibrary({ data, onUpdated, navigate }: StudentLibraryProps) {
  const student = (data.student || {}) as Record<string, unknown>;
  const overview = (data.overview || {}) as Record<string, unknown>;
  const catalogue = (Array.isArray(data.catalogue) ? data.catalogue : []) as Record<string, unknown>[];
  const issued = (Array.isArray(data.issued) ? data.issued : []) as Record<string, unknown>[];
  const reservations = (Array.isArray(data.reservations) ? data.reservations : []) as Record<string, unknown>[];
  const renewals = (Array.isArray(data.renewals) ? data.renewals : []) as Record<string, unknown>[];
  const history = (Array.isArray(data.history) ? data.history : []) as Record<string, unknown>[];
  const finesObj = (data.fines || {}) as Record<string, unknown>;
  const fineRecords = (Array.isArray(finesObj.records) ? finesObj.records : []) as Record<string, unknown>[];
  const feeInvoices = (Array.isArray(finesObj.fee_invoices) ? finesObj.fee_invoices : []) as Record<string, unknown>[];
  const feeTxns = (Array.isArray(finesObj.transactions) ? finesObj.transactions : []) as Record<string, unknown>[];
  const digitalResources = (Array.isArray(data.digital_resources) ? data.digital_resources : []) as Record<string, unknown>[];
  const announcements = (Array.isArray(data.announcements) ? data.announcements : []) as Record<string, unknown>[];
  const noDues = (data.no_dues || {}) as Record<string, unknown>;
  const notifs = (Array.isArray(data.notifications) ? data.notifications : []) as Record<string, unknown>[];

  const [tab, setTab] = useState<LibTab>("catalogue");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const [selectedBook, setSelectedBook] = useState<Record<string, unknown> | null>(null);
  const [reserveTarget, setReserveTarget] = useState<Record<string, unknown> | null>(null);
  const [resDesk, setResDesk] = useState("Main Circulation Desk");
  const [resNotes, setResNotes] = useState("");

  const [renewTarget, setRenewTarget] = useState<Record<string, unknown> | null>(null);
  const [renewReason, setRenewReason] = useState("");

  const [payInvoice, setPayInvoice] = useState<Record<string, unknown> | null>(null);
  const [payMethod, setPayMethod] = useState("UPI");
  const [receiptModal, setReceiptModal] = useState<Record<string, unknown> | null>(null);

  const [digitalViewer, setDigitalViewer] = useState<Record<string, unknown> | null>(null);

  async function runAction(fn: () => Promise<Record<string, unknown>>, successCb?: (res: Record<string, unknown>) => void) {
    setBusy(true);
    setErr(null);
    try {
      const res = await fn();
      if (res.ok === false || res.error) {
        setErr(String(res.error || "Operation failed"));
      } else {
        successCb?.(res);
        onUpdated(String(res.message || "Library record updated."));
      }
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Network error");
    } finally {
      setBusy(false);
    }
  }

  async function submitReservation(e: React.FormEvent) {
    e.preventDefault();
    if (!reserveTarget) return;
    await runAction(
      () =>
        boltFetch<Record<string, unknown>>("/api/student/library/reserve", {
          method: "POST",
          body: JSON.stringify({
            book_id: reserveTarget.id,
            collection_desk: resDesk,
            notes: resNotes,
          }),
        }),
      () => {
        setReserveTarget(null);
        setSelectedBook(null);
        setResNotes("");
        setTab("reservations");
      }
    );
  }

  async function cancelReservation(resId: string) {
    await runAction(() =>
      boltFetch<Record<string, unknown>>(`/api/student/library/reservations/${resId}/cancel`, { method: "POST" })
    );
  }

  async function submitRenewal(e: React.FormEvent) {
    e.preventDefault();
    if (!renewTarget) return;
    await runAction(
      () =>
        boltFetch<Record<string, unknown>>("/api/student/library/renew", {
          method: "POST",
          body: JSON.stringify({ issue_id: renewTarget.id, reason: renewReason }),
        }),
      () => {
        setRenewTarget(null);
        setRenewReason("");
      }
    );
  }

  async function openDigital(resId: string) {
    setBusy(true);
    setErr(null);
    try {
      const res = await boltFetch<Record<string, unknown>>(`/api/student/library/digital/${resId}/open`);
      if (res.ok === false || res.error) {
        setErr(String(res.error || "Access denied"));
      } else {
        setDigitalViewer(res);
      }
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Unable to open digital resource");
    } finally {
      setBusy(false);
    }
  }

  async function handlePayFine(e: React.FormEvent) {
    e.preventDefault();
    if (!payInvoice) return;
    const rem = Math.max(0, Number(payInvoice.amount || 0) - Number(payInvoice.paid || 0));
    await runAction(
      () =>
        boltFetch<Record<string, unknown>>("/api/student/fees/pay", {
          method: "POST",
          body: JSON.stringify({
            fee_id: payInvoice.id,
            amount: rem,
            payment_method: payMethod,
            simulate_outcome: "Success",
            idempotency_key: `LIBFINE-${payInvoice.id}-${Date.now()}`,
          }),
        }),
      () => {
        setPayInvoice(null);
      }
    );
  }

  async function openReceipt(txnId: string) {
    setBusy(true);
    setErr(null);
    try {
      const res = await boltFetch<Record<string, unknown>>(`/api/student/fees/receipt/${txnId}`);
      if (res.ok === false || res.error) setErr(String(res.error || "Receipt unavailable"));
      else setReceiptModal((res.receipt || res) as Record<string, unknown>);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to load receipt");
    } finally {
      setBusy(false);
    }
  }

  async function submitNoDues(reason: string) {
    await runAction(() =>
      boltFetch<Record<string, unknown>>("/api/student/library/no-dues/request", {
        method: "POST",
        body: JSON.stringify({ reason }),
      })
    );
  }

  const outstandingFines = Number(overview.outstanding_fines || 0);
  const dueSoonCount = Number(overview.due_soon || 0);
  const overdueCount = Number(overview.overdue || 0);

  return (
    <div className="stack" style={{ gap: 18 }}>
      {/* Membership & Policy Banner */}
      <div className="card" style={{ padding: "18px 20px" }}>
        <div className="row" style={{ flexWrap: "wrap", gap: 14, justifyContent: "space-between" }}>
          <div>
            <div className="row" style={{ gap: 10 }}>
              <h2 style={{ fontSize: "1.15rem", fontWeight: 700, color: "var(--color-primary)" }}>
                Central Library Portal
              </h2>
              <StatusBadge value={overview.account_status || "Active"} />
            </div>
            <p className="text-muted" style={{ fontSize: "0.84rem", marginTop: 4 }}>
              {s(student.name)} · Roll No: <strong>{s(student.roll_no)}</strong> · Member ID:{" "}
              <strong>{s(student.library_member_id)}</strong> · {s(student.course)} ({s(student.branch)}) ·{" "}
              {s(student.academic_year)}
            </p>
          </div>
          <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
            <span className="pill info">
              Max Books: {s(overview.max_books_allowed, "4")} · Loan: {s(overview.loan_days, "14")}d
            </span>
            <span className="pill info">Max Renewals: {s(overview.max_renewals, "2")}</span>
            <span className="pill info">Fine/Day: {fmtMoney(Number(overview.fine_per_day || 5))}</span>
          </div>
        </div>
      </div>

      {err && (
        <div
          className="card"
          style={{
            padding: "12px 16px",
            borderColor: "var(--color-danger)",
            background: "rgba(196, 71, 71, 0.06)",
            color: "var(--color-danger)",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
          }}
        >
          <span style={{ fontSize: "0.85rem", fontWeight: 500 }}>{err}</span>
          <button type="button" className="btn ghost sm" onClick={() => setErr(null)}>
            Dismiss
          </button>
        </div>
      )}

      {/* A. Library Overview KPIs */}
      <div className="kpi-grid">
        <KpiCard
          label="Currently Issued Books"
          value={`${s(overview.currently_issued, "0")} / ${s(overview.max_books_allowed, "4")}`}
          sub="Active loans"
          icon={<BookOpen size={17} />}
          onClick={() => setTab("issued")}
        />
        <KpiCard
          label="Books Due Soon"
          value={dueSoonCount}
          sub="Within 3 days / today"
          icon={<Clock size={17} />}
          tone={dueSoonCount > 0 ? "danger" : "default"}
          onClick={() => setTab("issued")}
        />
        <KpiCard
          label="Overdue Books"
          value={overdueCount}
          sub={overdueCount > 0 ? "Action required immediately" : "No overdue loans"}
          icon={<AlertTriangle size={17} />}
          tone={overdueCount > 0 ? "danger" : "success"}
          onClick={() => setTab("issued")}
        />
        <KpiCard
          label="Active Reservations"
          value={s(overview.active_reservations, "0")}
          sub="Hold & queue requests"
          icon={<BookMarked size={17} />}
          onClick={() => setTab("reservations")}
        />
        <KpiCard
          label="Outstanding Library Fines"
          value={fmtMoney(outstandingFines)}
          sub={outstandingFines > 0 ? "Pay via Fees / History tab" : "Zero pending dues"}
          icon={<Wallet size={17} />}
          tone={outstandingFines > 0 ? "danger" : "success"}
          onClick={() => setTab("history_fines")}
        />
        <KpiCard
          label="No-Dues Clearance"
          value={s(noDues.status, "Not Cleared")}
          sub="Library exit / sem status"
          icon={<ShieldCheck size={17} />}
          tone={s(noDues.status) === "Cleared" ? "success" : "default"}
          onClick={() => setTab("no_dues")}
        />
      </div>

      {/* Sub-navigation Tabs */}
      <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
        {[
          { id: "catalogue", label: `Book Catalogue (${catalogue.length})`, icon: <Search size={14} /> },
          { id: "issued", label: `My Issued & Renewals (${issued.length})`, icon: <BookOpen size={14} /> },
          { id: "reservations", label: `Reservations (${reservations.length})`, icon: <BookMarked size={14} /> },
          { id: "history_fines", label: "History & Fines", icon: <History size={14} /> },
          { id: "digital", label: `Digital Library (${digitalResources.length})`, icon: <Globe size={14} /> },
          { id: "no_dues", label: "No-Dues & Notices", icon: <FileCheck2 size={14} /> },
        ].map((t) => (
          <button
            key={t.id}
            type="button"
            className={`btn ${tab === t.id ? "primary" : "outline"} sm`}
            onClick={() => setTab(t.id as LibTab)}
          >
            {t.icon}
            {t.label}
          </button>
        ))}
      </div>

      {tab === "catalogue" && (
        <CatalogueTab
          catalogue={catalogue}
          onDetails={(book) => setSelectedBook(book)}
          onReserve={(book) => { setReserveTarget(book); setResNotes(""); }}
          onDigital={openDigital}
        />
      )}

      {tab === "issued" && (
        <IssuedTab
          issued={issued}
          renewals={renewals}
          busy={busy}
          onRenew={(iss) => { setRenewTarget(iss); setRenewReason(""); }}
        />
      )}

      {tab === "reservations" && (
        <ReservationsTab
          reservations={reservations}
          busy={busy}
          onCancel={(id) => cancelReservation(id)}
          onBrowse={() => setTab("catalogue")}
        />
      )}

      {tab === "history_fines" && (
        <HistoryFinesTab
          feeInvoices={feeInvoices}
          fineRecords={fineRecords}
          feeTxns={feeTxns}
          history={history}
          onOpenFees={() => navigate("Fees and Payments")}
          onPayInvoice={(inv) => setPayInvoice(inv)}
          onOpenReceipt={(id) => openReceipt(id)}
        />
      )}

      {tab === "digital" && (
        <DigitalTab digitalResources={digitalResources} busy={busy} onOpen={openDigital} />
      )}

      {tab === "no_dues" && (
        <NoDuesTab
          noDues={noDues}
          announcements={announcements}
          notifs={notifs}
          busy={busy}
          onRequestNoDues={submitNoDues}
        />
      )}

      {/* C. Book Details Modal */}
      {selectedBook && (
        <Modal open={true} title={s(selectedBook.title)} onClose={() => setSelectedBook(null)}>
          <div className="stack" style={{ gap: 10, fontSize: "0.86rem" }}>
            <div className="row" style={{ gap: 8 }}>
              <StatusBadge value={selectedBook.availability_status} />
              <span className="pill info">{s(selectedBook.category)}</span>
              <span className="pill info">{s(selectedBook.format)}</span>
            </div>
            <p className="text-muted">{s(selectedBook.description)}</p>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, padding: 12, background: "var(--bg-subtle)", borderRadius: 8 }}>
              <div><span className="text-muted">Author:</span> <strong>{s(selectedBook.author)}</strong></div>
              <div><span className="text-muted">Publisher:</span> <strong>{s(selectedBook.publisher)}</strong></div>
              <div><span className="text-muted">Edition / Year:</span> <strong>{s(selectedBook.edition)} ({s(selectedBook.year)})</strong></div>
              <div><span className="text-muted">ISBN:</span> <strong className="tabular">{s(selectedBook.isbn)}</strong></div>
              <div><span className="text-muted">Shelf Location:</span> <strong>{s(selectedBook.shelf_location)}</strong></div>
              <div><span className="text-muted">Copies:</span> <strong>{s(selectedBook.available_copies)} / {s(selectedBook.total_copies)} available</strong></div>
            </div>
            {Boolean(selectedBook.restricted) && (
              <div className="text-muted" style={{ fontSize: "0.8rem", color: "var(--color-warning)" }}>
                Policy Note: {s(selectedBook.restriction_reason, "Reference / restricted circulation.")}
              </div>
            )}
            <div className="row" style={{ justifyContent: "flex-end", gap: 8, marginTop: 8 }}>
              {selectedBook.digital_resource ? (
                <button type="button" className="btn outline" onClick={() => openDigital(s((selectedBook.digital_resource as Record<string, unknown>).id))}>
                  <ExternalLink size={14} /> Open Digital Copy
                </button>
              ) : null}
              {Boolean(selectedBook.can_reserve) && (
                <button type="button" className="btn primary" onClick={() => { setReserveTarget(selectedBook); setSelectedBook(null); }}>
                  <BookMarked size={14} /> Reserve Book
                </button>
              )}
              <button type="button" className="btn ghost" onClick={() => setSelectedBook(null)}>Close</button>
            </div>
          </div>
        </Modal>
      )}

      {/* E. Reserve Book Modal */}
      {reserveTarget && (
        <Modal open={true} title={`Reserve: ${s(reserveTarget.title)}`} onClose={() => setReserveTarget(null)}>
          <form onSubmit={submitReservation} className="stack" style={{ gap: 12 }}>
            <p className="text-muted" style={{ fontSize: "0.83rem" }}>
              {Number(reserveTarget.available_copies || 0) === 0
                ? "All copies are currently out. Submitting will place you in the Librarian availability queue."
                : "Available copy will be held for you at the selected circulation desk once confirmed by the Librarian."}
            </p>
            <div>
              <label className="label">Preferred Collection Desk</label>
              <select className="input" value={resDesk} onChange={(e) => setResDesk(e.target.value)}>
                <option value="Main Circulation Desk">Main Circulation Desk (Block A)</option>
                <option value="Reference Wing Counter">Reference Wing Counter</option>
                <option value="Reading Hall Extension Desk">Reading Hall Extension Desk</option>
              </select>
            </div>
            <div>
              <label className="label">Notes (Optional)</label>
              <textarea className="input" rows={3} value={resNotes} onChange={(e) => setResNotes(e.target.value)} placeholder="Purpose or preferred collection date..." />
            </div>
            <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
              <button type="button" className="btn outline" onClick={() => setReserveTarget(null)}>Cancel</button>
              <button type="submit" className="btn primary" disabled={busy}>Confirm Reservation Request</button>
            </div>
          </form>
        </Modal>
      )}

      {/* F. Renewal Confirmation Modal */}
      {renewTarget && (
        <Modal open={true} title={`Request Renewal: ${s(renewTarget.title)}`} onClose={() => setRenewTarget(null)}>
          <form onSubmit={submitRenewal} className="stack" style={{ gap: 12 }}>
            <div className="text-muted" style={{ fontSize: "0.83rem" }}>
              Current Due Date: <strong>{s(renewTarget.due_date)}</strong> · Renewals Used:{" "}
              <strong>{s(renewTarget.renewal_count, "0")} / {s(renewTarget.max_renewals, "2")}</strong>
            </div>
            <div>
              <label className="label">Reason for Extension</label>
              <textarea className="input" rows={3} value={renewReason} onChange={(e) => setRenewReason(e.target.value)} placeholder="e.g., Ongoing lab project or exam preparation" />
            </div>
            <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
              <button type="button" className="btn outline" onClick={() => setRenewTarget(null)}>Cancel</button>
              <button type="submit" className="btn primary" disabled={busy}>Submit Renewal Request</button>
            </div>
          </form>
        </Modal>
      )}

      {/* H. Pay Fine Modal */}
      {payInvoice && (
        <Modal open={true} title={`Settle Library Charge — ${s(payInvoice.id)}`} onClose={() => setPayInvoice(null)}>
          <form onSubmit={handlePayFine} className="stack" style={{ gap: 12 }}>
            <p className="text-muted" style={{ fontSize: "0.85rem" }}>
              {s(payInvoice.head)} · Amount:{" "}
              <strong>{fmtMoney(Number(payInvoice.amount || 0) - Number(payInvoice.paid || 0))}</strong>
            </p>
            <div>
              <label className="label">Payment Method (Verified via Accounts Gateway)</label>
              <select className="input" value={payMethod} onChange={(e) => setPayMethod(e.target.value)}>
                <option value="UPI">UPI</option>
                <option value="Debit Card">Debit Card</option>
                <option value="Credit Card">Credit Card</option>
                <option value="Net Banking">Net Banking</option>
              </select>
            </div>
            <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
              <button type="button" className="btn outline" onClick={() => setPayInvoice(null)}>Cancel</button>
              <button type="submit" className="btn primary" disabled={busy}>Pay & Issue Receipt</button>
            </div>
          </form>
        </Modal>
      )}

      {/* H. Receipt Modal */}
      {receiptModal && (
        <Modal open={true} title={`Fee Receipt — ${s(receiptModal.receipt_no)}`} onClose={() => setReceiptModal(null)}>
          <div className="stack" style={{ gap: 8, fontSize: "0.85rem" }}>
            <div className="row" style={{ justifyContent: "space-between" }}><span className="text-muted">Student</span><strong>{s(receiptModal.student_name)} ({s(receiptModal.roll_no)})</strong></div>
            <div className="row" style={{ justifyContent: "space-between" }}><span className="text-muted">Category</span><strong>{s(receiptModal.category)}</strong></div>
            <div className="row" style={{ justifyContent: "space-between" }}><span className="text-muted">Fee Head</span><strong>{s(receiptModal.fee_head)}</strong></div>
            <div className="row" style={{ justifyContent: "space-between" }}><span className="text-muted">Amount Paid</span><strong>{fmtMoney(Number(receiptModal.amount || 0))}</strong></div>
            <div className="row" style={{ justifyContent: "space-between" }}><span className="text-muted">Gateway Ref / Method</span><strong>{s(receiptModal.gateway_ref)} ({s(receiptModal.method)})</strong></div>
            <div className="row" style={{ justifyContent: "space-between" }}><span className="text-muted">Status</span><StatusBadge value={receiptModal.status} /></div>
            <div className="row" style={{ justifyContent: "flex-end", marginTop: 8 }}>
              <button type="button" className="btn primary sm" onClick={() => setReceiptModal(null)}>Close</button>
            </div>
          </div>
        </Modal>
      )}

      {/* I. Digital Resource Access Modal */}
      {digitalViewer && (
        <Modal open={true} title="Institutional Digital Library Reader" onClose={() => setDigitalViewer(null)}>
          <div className="stack" style={{ gap: 10, fontSize: "0.85rem" }}>
            <StatusBadge value={((digitalViewer.resource || {}) as Record<string, unknown>).license || "Licensed"} />
            <h4 style={{ fontWeight: 700 }}>{s(((digitalViewer.resource || {}) as Record<string, unknown>).title)}</h4>
            <p className="text-muted">{s(digitalViewer.viewer_summary)}</p>
            <div style={{ padding: 10, background: "var(--bg-subtle)", borderRadius: 8, fontSize: "0.8rem" }}>
              Authorized Borrower: <strong>{s(digitalViewer.access_granted_to)}</strong> · Session:{" "}
              <code className="tabular">{s(digitalViewer.session_token)}</code>
            </div>
            <div className="row" style={{ justifyContent: "flex-end" }}>
              <button type="button" className="btn primary sm" onClick={() => setDigitalViewer(null)}>Close Reader</button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}
