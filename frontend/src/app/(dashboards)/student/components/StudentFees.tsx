"use client";

import React, { useMemo, useState } from "react";
import {
  AlertTriangle,
  Award,
  Building2,
  Bus,
  Calendar as CalendarIcon,
  CheckCircle2,
  CreditCard,
  Download,
  HelpCircle,
  Printer,
  Receipt,
  Wallet,
} from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { fmtMoney, KpiCard, Modal, ProgressBarRow, SectionCard, StatusBadge } from "@/components/ui/Primitives";

interface StudentFeesProps {
  data: Record<string, unknown>;
  onUpdated: (msg: string) => void;
}

const FEE_REQUEST_CATEGORIES = [
  "Payment Not Reflected",
  "Failed Transaction Amount Deducted",
  "Receipt Not Generated",
  "Incorrect Fee Entry",
  "Scholarship Not Applied",
  "Concession-Related Enquiry",
  "Duplicate Payment",
  "Refund Enquiry",
];

function s(v: unknown, fallback = "—"): string {
  if (v === null || v === undefined || v === "") return fallback;
  return String(v);
}

export default function StudentFees({ data, onUpdated }: StudentFeesProps) {
  const summary = (data.summary || {}) as Record<string, unknown>;
  const feeList = (Array.isArray(data.fees) ? data.fees : []) as Record<string, unknown>[];
  const transactions = (Array.isArray(data.transactions) ? data.transactions : []) as Record<string, unknown>[];
  const scholarships = (Array.isArray(data.scholarships) ? data.scholarships : []) as Record<string, unknown>[];
  const reminders = (Array.isArray(data.reminders) ? data.reminders : []) as Record<string, unknown>[];
  const feeRequests = (Array.isArray(data.fee_requests) ? data.fee_requests : []) as Record<string, unknown>[];
  const linked = (data.linked_services || {}) as Record<string, unknown>;
  const config = (data.config || {}) as Record<string, unknown>;
  const methods = (Array.isArray(config.supported_methods) ? config.supported_methods : ["UPI", "Debit Card", "Credit Card", "Net Banking"]) as string[];

  // Filters: Fee Account
  const years = useMemo(() => Array.from(new Set(feeList.map((f) => s(f.academic_year)))).sort(), [feeList]);
  const sems = useMemo(() => Array.from(new Set(feeList.map((f) => s(f.semester)))).sort(), [feeList]);
  const cats = useMemo(() => Array.from(new Set(feeList.map((f) => s(f.category)))).sort(), [feeList]);

  const [yearF, setYearF] = useState("ALL");
  const [semF, setSemF] = useState("ALL");
  const [catF, setCatF] = useState("ALL");

  const filteredFees = useMemo(
    () =>
      feeList.filter((f) => {
        if (yearF !== "ALL" && s(f.academic_year) !== yearF) return false;
        if (semF !== "ALL" && s(f.semester) !== semF) return false;
        if (catF !== "ALL" && s(f.category) !== catF) return false;
        return true;
      }),
    [feeList, yearF, semF, catF]
  );

  // Filters: Transactions
  const [txnFrom, setTxnFrom] = useState("");
  const [txnTo, setTxnTo] = useState("");
  const [txnCat, setTxnCat] = useState("ALL");
  const [txnStatus, setTxnStatus] = useState("ALL");

  const filteredTxns = useMemo(
    () =>
      transactions.filter((t) => {
        const dt = s(t.date, "");
        if (txnFrom && dt < txnFrom) return false;
        if (txnTo && dt > txnTo) return false;
        if (txnCat !== "ALL" && s(t.category) !== txnCat) return false;
        if (txnStatus !== "ALL" && s(t.status) !== txnStatus) return false;
        return true;
      }),
    [transactions, txnFrom, txnTo, txnCat, txnStatus]
  );

  // Payment flow state
  const [payFee, setPayFee] = useState<Record<string, unknown> | null>(null);
  const [payMethod, setPayMethod] = useState<string>(methods[0] || "UPI");
  const [payAmount, setPayAmount] = useState<string>("");
  const [payOutcome, setPayOutcome] = useState<"Success" | "Failed" | "Pending" | "Cancelled">("Success");
  const [payIdemKey, setPayIdemKey] = useState<string>("");
  const [payConfirm, setPayConfirm] = useState(false);
  const [payBusy, setPayBusy] = useState(false);
  const [errMsg, setErrMsg] = useState("");

  // Official Receipt modal
  const [receipt, setReceipt] = useState<Record<string, unknown> | null>(null);

  // Fee Request form
  const [reqCat, setReqCat] = useState(FEE_REQUEST_CATEGORIES[0]);
  const [reqFeeId, setReqFeeId] = useState("");
  const [reqTxnRef, setReqTxnRef] = useState("");
  const [reqDesc, setReqDesc] = useState("");
  const [reqBusy, setReqBusy] = useState(false);

  function openPayModal(fee: Record<string, unknown>) {
    const rem = Number(fee.remaining ?? 0);
    setErrMsg("");
    setPayFee(fee);
    setPayAmount(String(rem));
    setPayMethod(methods[0] || "UPI");
    setPayOutcome("Success");
    setPayIdemKey(`IDEM-${fee.id}-${Date.now()}`);
    setPayConfirm(false);
  }

  async function executePayment() {
    if (!payFee) return;
    setErrMsg("");
    setPayBusy(true);
    try {
      const rem = Number(payFee.remaining ?? 0);
      const amtNum = payFee.allow_partial ? Math.max(1, Math.min(rem, Number(payAmount) || rem)) : rem;
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/fees/pay", {
        method: "POST",
        body: JSON.stringify({
          fee_id: String(payFee.id),
          payment_method: payMethod,
          amount: amtNum,
          idempotency_key: payIdemKey,
          simulate_outcome: payOutcome,
        }),
      });
      setPayFee(null);
      setPayConfirm(false);
      onUpdated(res.message || "Payment verified and recorded.");
    } catch (err) {
      setPayFee(null);
      setPayConfirm(false);
      setErrMsg(err instanceof Error ? err.message : "Payment could not be completed.");
      onUpdated("Transaction status recorded (see Payment History).");
    } finally {
      setPayBusy(false);
    }
  }

  async function openVerifiedReceipt(txnId: string) {
    setErrMsg("");
    try {
      const res = await boltFetch<{ ok: boolean; receipt?: Record<string, unknown> }>(`/api/student/fees/receipt/${txnId}`);
      if (res.ok && res.receipt) setReceipt(res.receipt);
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "Receipt unavailable.");
    }
  }

  function downloadReceiptTxt(rc: Record<string, unknown>) {
    const lines = [
      `OFFICIAL FEE RECEIPT — ${s(rc.institution)}`,
      `Receipt No: ${s(rc.receipt_no)}`,
      `Transaction ID: ${s(rc.transaction_id)} (Gateway Ref: ${s(rc.gateway_ref)})`,
      `Payment Date: ${s(rc.payment_date)} | Method: ${s(rc.payment_method)}`,
      "",
      `Student: ${s(rc.student_name)} | Roll No: ${s(rc.roll_no)} | ID: ${s(rc.student_id)}`,
      `Programme: ${s(rc.course)} | Academic Year: ${s(rc.academic_year)} (Sem ${s(rc.semester)})`,
      `Fee Head: ${s(rc.fee_head)}`,
      `Description: ${s(rc.fee_description)}`,
      `Amount Paid: ${fmtMoney(Number(rc.amount_paid ?? 0))}`,
      "",
      `${s(rc.authorized_by)}`,
    ];
    const blob = new Blob([lines.join("\n")], { type: "text/plain;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${s(rc.receipt_no, "receipt")}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function submitFeeRequest(e: React.FormEvent) {
    e.preventDefault();
    setErrMsg("");
    if (reqDesc.trim().length < 10) {
      setErrMsg("Provide at least 10 characters explaining your fee enquiry.");
      return;
    }
    setReqBusy(true);
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/fees/requests", {
        method: "POST",
        body: JSON.stringify({
          category: reqCat,
          fee_id: reqFeeId || null,
          transaction_ref: reqTxnRef || null,
          description: reqDesc.trim(),
        }),
      });
      setReqDesc("");
      setReqTxnRef("");
      onUpdated(res.message || "Request sent to Accounts Department.");
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "Could not submit fee request.");
    } finally {
      setReqBusy(false);
    }
  }

  const totalFees = Number(summary.total_fees ?? 0);
  const amountPaid = Number(summary.amount_paid ?? 0);
  const outstanding = Number(summary.outstanding ?? 0);
  const settledPct = Number(summary.settled_pct ?? 0);
  const transport = (linked.transport || null) as Record<string, unknown> | null;
  const hostel = (linked.hostel || null) as Record<string, unknown> | null;

  return (
    <div className="stack" style={{ gap: 18 }}>
      <div className="cms-page-head">
        <div>
          <h1 className="page-title">Fees & Payments</h1>
          <p className="text-muted" style={{ margin: "2px 0 0" }}>
            Official Accountant fee ledger, verified gateway payments, receipts, scholarships & transport/hostel charges
          </p>
        </div>
        <StatusBadge value={summary.payment_status || "Pending"} />
      </div>

      {errMsg && (
        <div className="alert alert-err" role="alert">
          <span>{errMsg}</span>
          <button type="button" className="btn btn-sm" onClick={() => setErrMsg("")}>Dismiss</button>
        </div>
      )}

      {/* A. Fee Summary Cards */}
      <section className="kpi-grid">
        <KpiCard label="Total Applicable Fees" value={fmtMoney(totalFees)} sub={`Concessions: ${fmtMoney(Number(summary.total_concession ?? 0))}`} icon={<Wallet size={16} />} />
        <KpiCard label="Amount Paid" value={fmtMoney(amountPaid)} sub={`${settledPct}% settled`} tone="success" icon={<CheckCircle2 size={16} />} />
        <KpiCard label="Outstanding Balance" value={fmtMoney(outstanding)} sub="Accountant verified due" tone={outstanding > 0 ? "danger" : "success"} icon={<AlertTriangle size={16} />} />
        <KpiCard label="Next Due Date" value={s(summary.next_due_date, "All Clear")} sub={`Status: ${s(summary.payment_status)}`} icon={<CalendarIcon size={16} />} />
      </section>

      <SectionCard title="Overall Fee Settlement Progress" subtitle="All amounts reflect verified Accountant records only">
        <ProgressBarRow
          label={`Settled ${fmtMoney(amountPaid)} of ${fmtMoney(totalFees)}`}
          valueLabel={`${settledPct}%`}
          percent={settledPct}
          color={outstanding === 0 ? "var(--color-success)" : "var(--color-accent)"}
        />
      </SectionCard>

      {/* G. Due Reminders */}
      {reminders.length > 0 && (
        <SectionCard title={`Outstanding Dues & Reminders (${reminders.length})`} subtitle="Upcoming deadlines and overdue notices">
          <div className="stack" style={{ gap: 8 }}>
            {reminders.map((r) => (
              <div key={s(r.id)} className={r.severity === "danger" ? "alert alert-err" : "alert"}>
                <AlertTriangle size={15} />
                <div>
                  <strong>{s(r.title)}</strong>
                  <div className="text-muted" style={{ fontSize: 12.5 }}>{s(r.message)}</div>
                </div>
              </div>
            ))}
          </div>
        </SectionCard>
      )}

      {/* B & C. Fee Account Breakdown & Pay Action */}
      <SectionCard title={`Fee Account Details (${filteredFees.length})`} subtitle="Filter by academic year, semester, or fee category">
        <div className="form-grid" style={{ marginBottom: 14 }}>
          <div className="field">
            <label>Academic Year</label>
            <select value={yearF} onChange={(e) => setYearF(e.target.value)}>
              <option value="ALL">All Years</option>
              {years.map((y) => <option key={y} value={y}>{y}</option>)}
            </select>
          </div>
          <div className="field">
            <label>Semester</label>
            <select value={semF} onChange={(e) => setSemF(e.target.value)}>
              <option value="ALL">All Semesters</option>
              {sems.map((sm) => <option key={sm} value={String(sm)}>Semester {sm}</option>)}
            </select>
          </div>
          <div className="field">
            <label>Fee Category</label>
            <select value={catF} onChange={(e) => setCatF(e.target.value)}>
              <option value="ALL">All Categories</option>
              {cats.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Fee Head & Description</th>
                <th>Year / Sem</th>
                <th>Original</th>
                <th>Concession</th>
                <th>Payable</th>
                <th>Paid</th>
                <th>Balance</th>
                <th>Due Date</th>
                <th>Status</th>
                <th style={{ textAlign: "right" }}>Pay</th>
              </tr>
            </thead>
            <tbody>
              {filteredFees.map((f) => {
                const rem = Number(f.remaining ?? 0);
                return (
                  <tr key={s(f.id)}>
                    <td>
                      <strong>{s(f.head)}</strong>
                      <div className="text-muted" style={{ fontSize: 11.5 }}>{s(f.description)}</div>
                    </td>
                    <td className="tabular">{s(f.academic_year)} · Sem {s(f.semester)}</td>
                    <td className="tabular">{fmtMoney(Number(f.original_amount ?? f.amount ?? 0))}</td>
                    <td className="tabular" style={{ color: "var(--color-success)" }}>
                      {Number(f.concession_amount ?? 0) > 0 ? `−${fmtMoney(Number(f.concession_amount))}` : "—"}
                    </td>
                    <td className="tabular"><strong>{fmtMoney(Number(f.amount ?? 0))}</strong></td>
                    <td className="tabular">{fmtMoney(Number(f.paid ?? 0))}</td>
                    <td className="tabular" style={{ color: rem > 0 ? "var(--color-danger)" : undefined, fontWeight: rem > 0 ? 700 : 400 }}>
                      {fmtMoney(rem)}
                    </td>
                    <td className="tabular">{s(f.due_date)}</td>
                    <td><StatusBadge value={f.display_status} /></td>
                    <td style={{ textAlign: "right" }}>
                      {rem > 0 ? (
                        <button type="button" className="btn btn-sm btn-primary" onClick={() => openPayModal(f)}>
                          <CreditCard size={13} /> Pay {f.allow_partial ? "(Part/Full)" : ""}
                        </button>
                      ) : (
                        <span className="text-muted" style={{ fontSize: 12 }}>Settled</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </SectionCard>

      {/* F & H. Scholarships + Integrated Transport & Hostel Billing */}
      <div className="grid-2">
        <SectionCard title="Scholarships, Concessions & Adjustments" subtitle="Approved adjustments maintained by Accounts">
          {scholarships.length === 0 ? (
            <p className="text-muted" style={{ margin: 0 }}>No scholarships or concessions applied.</p>
          ) : (
            <div className="stack" style={{ gap: 10 }}>
              {scholarships.map((sc) => (
                <div key={s(sc.id)} className="list-item" style={{ flexDirection: "column", alignItems: "stretch", gap: 6 }}>
                  <div className="row">
                    <strong><Award size={13} /> {s(sc.name)}</strong>
                    <StatusBadge value={sc.status} />
                  </div>
                  <div className="kv-grid">
                    <div><div className="kv-key">Approved Benefit</div><div className="kv-val tabular">{fmtMoney(Number(sc.approved_amount ?? 0))}</div></div>
                    <div><div className="kv-key">Adjusted Against Fees</div><div className="kv-val tabular">{fmtMoney(Number(sc.adjusted_amount ?? 0))}</div></div>
                    <div><div className="kv-key">Academic Year</div><div className="kv-val">{s(sc.academic_year)}</div></div>
                    <div><div className="kv-key">Authority</div><div className="kv-val">{s(sc.authority)}</div></div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </SectionCard>

        <SectionCard title="Integrated Transport & Hostel Billing" subtitle="Consolidated directly from approved allocations">
          <div className="stack" style={{ gap: 10 }}>
            <div className="list-item" style={{ flexDirection: "column", alignItems: "stretch", gap: 4 }}>
              <div className="row">
                <strong><Bus size={13} /> Transport Allocation</strong>
                <StatusBadge value={transport ? transport.fee_status : "Not Opted"} />
              </div>
              {transport ? (
                <div className="text-muted" style={{ fontSize: 12.5 }}>
                  Route {s(transport.route_id)} · Stop: {s(transport.stop)} · Status: {s(transport.status)}
                </div>
              ) : (
                <div className="text-muted" style={{ fontSize: 12.5 }}>No active transport allocation.</div>
              )}
            </div>

            <div className="list-item" style={{ flexDirection: "column", alignItems: "stretch", gap: 4 }}>
              <div className="row">
                <strong><Building2 size={13} /> Hostel Allocation</strong>
                <StatusBadge value={hostel ? hostel.fee_status : "Not Allotted"} />
              </div>
              {hostel ? (
                <div className="text-muted" style={{ fontSize: 12.5 }}>
                  Block {s(hostel.block_id)} · Room {s(hostel.room_no)} ({s(hostel.bed)}) · Status: {s(hostel.status)}
                </div>
              ) : (
                <div className="text-muted" style={{ fontSize: 12.5 }}>No hostel room allotted.</div>
              )}
            </div>
          </div>
        </SectionCard>
      </div>

      {/* D & E. Payment History & Verified Receipts */}
      <SectionCard title={`Payment History (${filteredTxns.length})`} subtitle="Official receipts are generated strictly for verified successful transactions">
        <div className="form-grid" style={{ marginBottom: 14 }}>
          <div className="field"><label>From Date</label><input type="date" value={txnFrom} onChange={(e) => setTxnFrom(e.target.value)} /></div>
          <div className="field"><label>To Date</label><input type="date" value={txnTo} onChange={(e) => setTxnTo(e.target.value)} /></div>
          <div className="field">
            <label>Category</label>
            <select value={txnCat} onChange={(e) => setTxnCat(e.target.value)}>
              <option value="ALL">All Categories</option>
              {cats.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
          <div className="field">
            <label>Transaction Status</label>
            <select value={txnStatus} onChange={(e) => setTxnStatus(e.target.value)}>
              <option value="ALL">All Statuses</option>
              {["Verified", "Pending", "Failed", "Cancelled"].map((st) => <option key={st} value={st}>{st}</option>)}
            </select>
          </div>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Txn ID</th>
                <th>Date</th>
                <th>Category</th>
                <th>Method</th>
                <th>Gateway Ref</th>
                <th>Amount</th>
                <th>Status</th>
                <th style={{ textAlign: "right" }}>Receipt</th>
              </tr>
            </thead>
            <tbody>
              {filteredTxns.map((t) => {
                const isVerified = t.status === "Verified" && Boolean(t.receipt_no);
                return (
                  <tr key={s(t.id)}>
                    <td><strong>{s(t.id)}</strong></td>
                    <td className="tabular">{s(t.date)}</td>
                    <td>{s(t.category)}</td>
                    <td>{s(t.method)}</td>
                    <td className="tabular text-muted">{s(t.gateway_ref)}</td>
                    <td className="tabular">{fmtMoney(Number(t.amount ?? 0))}</td>
                    <td><StatusBadge value={t.status} /></td>
                    <td style={{ textAlign: "right" }}>
                      {isVerified ? (
                        <button type="button" className="btn btn-sm btn-outline" onClick={() => openVerifiedReceipt(s(t.id))}>
                          <Receipt size={13} /> {s(t.receipt_no)}
                        </button>
                      ) : (
                        <span className="text-muted" style={{ fontSize: 11.5 }}>Not issued</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </SectionCard>

      {/* I. Fee-Related Requests */}
      <SectionCard title={`Fee-Related Requests & Disputes (${feeRequests.length})`} subtitle="Routed to Accounts Department for resolution">
        <form onSubmit={submitFeeRequest} className="card stack" style={{ padding: 14, background: "var(--color-bg)", marginBottom: 14 }}>
          <div className="form-grid">
            <div className="field">
              <label>Request Category</label>
              <select value={reqCat} onChange={(e) => setReqCat(e.target.value)}>
                {FEE_REQUEST_CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
            <div className="field">
              <label>Related Fee Invoice (Optional)</label>
              <select value={reqFeeId} onChange={(e) => setReqFeeId(e.target.value)}>
                <option value="">General Enquiry</option>
                {feeList.map((f) => <option key={s(f.id)} value={s(f.id)}>{s(f.id)} – {s(f.head)}</option>)}
              </select>
            </div>
            <div className="field">
              <label>Transaction / Gateway Ref (Optional)</label>
              <input value={reqTxnRef} onChange={(e) => setReqTxnRef(e.target.value)} placeholder="e.g. TXN-003" />
            </div>
          </div>
          <div className="field">
            <label>Description</label>
            <textarea rows={2} value={reqDesc} onChange={(e) => setReqDesc(e.target.value)} placeholder="Describe your fee or transaction issue (min 10 chars)..." required />
          </div>
          <div className="row" style={{ justifyContent: "flex-end" }}>
            <button type="submit" className="btn btn-sm btn-primary" disabled={reqBusy}>
              <HelpCircle size={13} /> Submit to Accountant
            </button>
          </div>
        </form>

        {feeRequests.length > 0 && (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Category</th>
                  <th>Txn Ref</th>
                  <th>Status</th>
                  <th>Response</th>
                </tr>
              </thead>
              <tbody>
                {feeRequests.map((r) => (
                  <tr key={s(r.id)}>
                    <td><strong>{s(r.id)}</strong></td>
                    <td>{s(r.category)}</td>
                    <td className="tabular">{s(r.transaction_ref)}</td>
                    <td><StatusBadge value={r.status} /></td>
                    <td className="text-muted">{s(r.response)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      {/* C. Gateway Payment Modal with Confirmation */}
      <Modal open={!!payFee} title={payFee ? `Pay ${s(payFee.head)}` : "Fee Payment"} onClose={() => setPayFee(null)}>
        {payFee && (
          <div className="stack" style={{ gap: 12 }}>
            <div className="kv-grid">
              <div><div className="kv-key">Invoice</div><div className="kv-val">{s(payFee.id)}</div></div>
              <div><div className="kv-key">Balance Due</div><div className="kv-val">{fmtMoney(Number(payFee.remaining ?? 0))}</div></div>
            </div>
            <div className="field">
              <label>Payable Amount {payFee.allow_partial ? "(Partial Enabled)" : "(Full Payment Required)"}</label>
              <input
                type="number"
                value={payAmount}
                disabled={!payFee.allow_partial}
                min={1}
                max={Number(payFee.remaining ?? 0)}
                onChange={(e) => setPayAmount(e.target.value)}
              />
            </div>
            <div className="field">
              <label>Payment Method</label>
              <select value={payMethod} onChange={(e) => setPayMethod(e.target.value)}>
                {methods.map((m) => <option key={m} value={m}>{m}</option>)}
              </select>
            </div>
            <div className="field">
              <label>Gateway Verification Test Outcome</label>
              <select value={payOutcome} onChange={(e) => setPayOutcome(e.target.value as "Success" | "Failed" | "Pending" | "Cancelled")}>
                <option value="Success">Verified Success</option>
                <option value="Pending">Gateway Pending</option>
                <option value="Failed">Gateway Failed</option>
                <option value="Cancelled">User Cancelled</option>
              </select>
            </div>

            {!payConfirm ? (
              <div className="row" style={{ justifyContent: "flex-end" }}>
                <button type="button" className="btn btn-sm" onClick={() => setPayFee(null)}>Cancel</button>
                <button type="button" className="btn btn-sm btn-primary" onClick={() => setPayConfirm(true)}>Review Payment</button>
              </div>
            ) : (
              <div className="alert" style={{ justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                <span>Confirm {fmtMoney(Number(payAmount))} via {payMethod}? Backend verifies settlement before updating dues.</span>
                <div className="row" style={{ gap: 6 }}>
                  <button type="button" className="btn btn-sm" onClick={() => setPayConfirm(false)}>Back</button>
                  <button type="button" className="btn btn-sm btn-primary" disabled={payBusy} onClick={executePayment}>
                    {payBusy ? "Processing..." : "Confirm & Pay"}
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </Modal>

      {/* E. Verified Official Fee Receipt Modal */}
      <Modal open={!!receipt} title={receipt ? `Official Fee Receipt · ${s(receipt.receipt_no)}` : "Fee Receipt"} onClose={() => setReceipt(null)}>
        {receipt && (
          <div className="stack" style={{ gap: 12 }}>
            <div className="row">
              <strong>{s(receipt.institution)}</strong>
              <span className="pill ok">Verified Receipt</span>
            </div>
            <div className="kv-grid">
              <div><div className="kv-key">Receipt Number</div><div className="kv-val">{s(receipt.receipt_no)}</div></div>
              <div><div className="kv-key">Transaction ID</div><div className="kv-val">{s(receipt.transaction_id)}</div></div>
              <div><div className="kv-key">Gateway Reference</div><div className="kv-val">{s(receipt.gateway_ref)}</div></div>
              <div><div className="kv-key">Payment Date & Method</div><div className="kv-val">{s(receipt.payment_date)} · {s(receipt.payment_method)}</div></div>
              <div><div className="kv-key">Student</div><div className="kv-val">{s(receipt.student_name)} ({s(receipt.roll_no)})</div></div>
              <div><div className="kv-key">Course / Semester</div><div className="kv-val">{s(receipt.course)} · Sem {s(receipt.semester)}</div></div>
              <div><div className="kv-key">Fee Category</div><div className="kv-val">{s(receipt.fee_head)}</div></div>
              <div><div className="kv-key">Amount Paid</div><div className="kv-val"><strong>{fmtMoney(Number(receipt.amount_paid ?? 0))}</strong></div></div>
            </div>
            <div className="text-muted" style={{ fontSize: 12 }}>{s(receipt.authorized_by)}</div>
            <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
              <button type="button" className="btn btn-sm btn-outline" onClick={() => downloadReceiptTxt(receipt)}>
                <Download size={13} /> Download Receipt
              </button>
              <button type="button" className="btn btn-sm btn-primary" onClick={() => window.print()}>
                <Printer size={13} /> Print Receipt
              </button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
