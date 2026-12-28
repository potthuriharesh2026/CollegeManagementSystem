"use client";

import React, { useMemo, useState } from "react";
import {
  Award,
  Bell,
  Building2,
  Calendar as CalendarIcon,
  CheckCircle2,
  CreditCard,
  Download,
  HelpCircle,
  Lock,
  Printer,
  RefreshCw,
  ShieldCheck,
  Ticket,
} from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { fmtMoney, KpiCard, Modal, SectionCard, StatusBadge, WelcomeBanner } from "@/components/ui/Primitives";
import { s } from "./exams/examUtils";
import EligibilityTab from "./exams/EligibilityTab";
import HallTicketsTab from "./exams/HallTicketsTab";
import RequestsTab from "./exams/RequestsTab";

interface StudentExamsProps {
  data: Record<string, unknown>;
  onUpdated: (msg: string) => void;
}

type ExamTab =
  | "eligibility"
  | "registration"
  | "hall_tickets"
  | "timetable"
  | "post_exam"
  | "requests";

export default function StudentExams({ data, onUpdated }: StudentExamsProps) {
  const overview = (data.overview || {}) as Record<string, unknown>;
  const notifications = (Array.isArray(data.notifications) ? data.notifications : []) as Record<string, unknown>[];
  const cycles = (Array.isArray(data.cycles) ? data.cycles : []) as Record<string, unknown>[];
  const eligibility = (Array.isArray(data.eligibility) ? data.eligibility : []) as Record<string, unknown>[];
  const registrations = (Array.isArray(data.registrations) ? data.registrations : []) as Record<string, unknown>[];
  const availableSubjects = (Array.isArray(data.available_subjects) ? data.available_subjects : []) as Record<string, unknown>[];
  const feeLedger = (data.fee_ledger || {}) as Record<string, unknown>;
  const feeItems = (Array.isArray(feeLedger.items) ? feeLedger.items : []) as Record<string, unknown>[];
  const txns = (Array.isArray(feeLedger.transactions) ? feeLedger.transactions : []) as Record<string, unknown>[];
  const hallTickets = (Array.isArray(data.hall_tickets) ? data.hall_tickets : []) as Record<string, unknown>[];
  const timetable = (Array.isArray(data.timetable) ? data.timetable : []) as Record<string, unknown>[];
  const seating = (Array.isArray(data.seating) ? data.seating : []) as Record<string, unknown>[];
  const history = (Array.isArray(data.history) ? data.history : []) as Record<string, unknown>[];
  const revaluation = (data.revaluation || {}) as Record<string, unknown>;
  const revConfig = (revaluation.config || {}) as Record<string, unknown>;
  const revPublished = (Array.isArray(revaluation.published_subjects) ? revaluation.published_subjects : []) as Record<string, unknown>[];
  const revRequests = (Array.isArray(revaluation.requests) ? revaluation.requests : []) as Record<string, unknown>[];
  const supplementary = (data.supplementary || {}) as Record<string, unknown>;
  const supConfig = (supplementary.config || {}) as Record<string, unknown>;
  const backlogs = (Array.isArray(supplementary.backlogs) ? supplementary.backlogs : []) as Record<string, unknown>[];
  const supRegs = (Array.isArray(supplementary.registrations) ? supplementary.registrations : []) as Record<string, unknown>[];
  const grievances = (Array.isArray(data.grievances) ? data.grievances : []) as Record<string, unknown>[];

  const [tab, setTab] = useState<ExamTab>("eligibility");
  const [busy, setBusy] = useState(false);
  const [errMsg, setErrMsg] = useState("");

  // Registration selection state
  const openCycles = useMemo(() => cycles.filter((c) => c.status === "Open" && c.id !== "CYC-2026-S"), [cycles]);
  const [regCycle, setRegCycle] = useState<string>(String(openCycles[0]?.id || "CYC-2026-R"));
  const [selectedCodes, setSelectedCodes] = useState<string[]>([]);

  // Payment modal state
  const [payFee, setPayFee] = useState<Record<string, unknown> | null>(null);
  const [payMethod, setPayMethod] = useState<"UPI" | "Card" | "NetBanking">("UPI");
  const [payOutcome, setPayOutcome] = useState<"Success" | "Failed">("Success");

  // Hall ticket modal preview
  const [viewHt, setViewHt] = useState<Record<string, unknown> | null>(null);

  // Timetable view filter
  const [ttFilter, setTtFilter] = useState("ALL");

  // Revaluation form state
  const [revCode, setRevCode] = useState<string>(String(revPublished[0]?.subject_code || "CS401"));
  const [revType, setRevType] = useState("Revaluation");
  const [revReason, setRevReason] = useState("");

  // Supplementary state
  const [supSelected, setSupSelected] = useState<string[]>([]);

  const eligibleOpen = availableSubjects.filter((x) => Boolean(x.attendance_eligible));

  function toggleCode(code: string) {
    setSelectedCodes((prev) => (prev.includes(code) ? prev.filter((c) => c !== code) : [...prev, code]));
  }

  async function submitExamRegistration(e: React.FormEvent) {
    e.preventDefault();
    setErrMsg("");
    if (selectedCodes.length === 0) {
      setErrMsg("Select at least one eligible subject to register.");
      return;
    }
    setBusy(true);
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/exams/register", {
        method: "POST",
        body: JSON.stringify({ cycle_id: regCycle, subject_codes: selectedCodes }),
      });
      setSelectedCodes([]);
      onUpdated(res.message || "Registration submitted.");
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "Registration failed.");
    } finally {
      setBusy(false);
    }
  }

  async function executePayment(e: React.FormEvent) {
    e.preventDefault();
    if (!payFee) return;
    setErrMsg("");
    setBusy(true);
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/exams/pay", {
        method: "POST",
        body: JSON.stringify({
          fee_id: String(payFee.id),
          payment_method: payMethod,
          simulate_outcome: payOutcome,
        }),
      });
      setPayFee(null);
      onUpdated(res.message || "Payment verified.");
    } catch (err) {
      setPayFee(null);
      setErrMsg(err instanceof Error ? err.message : "Payment failed.");
    } finally {
      setBusy(false);
    }
  }

  async function submitRevaluation(e: React.FormEvent) {
    e.preventDefault();
    setErrMsg("");
    setBusy(true);
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/exams/revaluation", {
        method: "POST",
        body: JSON.stringify({ subject_code: revCode, service_type: revType, reason: revReason }),
      });
      setRevReason("");
      onUpdated(res.message || "Revaluation request submitted.");
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "Could not submit revaluation.");
    } finally {
      setBusy(false);
    }
  }

  async function submitSupplementary(e: React.FormEvent) {
    e.preventDefault();
    setErrMsg("");
    if (supSelected.length === 0) {
      setErrMsg("Select at least one eligible backlog subject.");
      return;
    }
    setBusy(true);
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/exams/supplementary", {
        method: "POST",
        body: JSON.stringify({ subject_codes: supSelected }),
      });
      setSupSelected([]);
      onUpdated(res.message || "Supplementary registration created.");
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "Supplementary registration failed.");
    } finally {
      setBusy(false);
    }
  }

  function downloadTimetableCsv() {
    const rows = [
      ["Date", "Day", "Subject Code", "Subject Name", "Type", "Session", "Time", "Reporting", "Duration", "Status"],
      ...timetable.map((t) =>
        [t.date, t.day, t.subject_code, t.subject_name, t.exam_type, t.session, `${t.start_time}-${t.end_time}`, t.reporting_time, t.duration, t.status]
          .map((v) => `"${String(v ?? "").replace(/"/g, '""')}"`)
          .join(",")
      ),
    ];
    const blob = new Blob([rows.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `exam_timetable_v${s(data.timetable_version, "1")}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  const filteredTimetable = timetable.filter((t) => ttFilter === "ALL" || s(t.exam_type) === ttFilter);

  return (
    <div className="stack" style={{ gap: 18 }}>
      <WelcomeBanner
        title="Examination Management Portal"
        subtitle={`${s(overview.active_session)} · Academic Year ${s(overview.academic_year)} · Semester ${s(overview.semester)}`}
        status={s(overview.eligibility_status, "Pending")}
        meta={[
          ["Next Examination", overview.next_exam_date],
          ["Open Cycles", overview.open_registrations],
          ["Exam Fee Due", fmtMoney(Number(feeLedger.total_due ?? 0))],
          ["Timetable Version", `v${s(data.timetable_version, "1")}`],
        ]}
      />

      {errMsg && (
        <div className="alert alert-err" role="alert">
          <span>{errMsg}</span>
          <button type="button" className="btn btn-sm" onClick={() => setErrMsg("")}>Dismiss</button>
        </div>
      )}

      {/* A. Examination Overview KPIs */}
      <section className="kpi-grid">
        <KpiCard label="Upcoming Exams" value={s(overview.upcoming_exams, "0")} sub={`Next: ${s(overview.next_exam_date)}`} icon={<CalendarIcon size={16} />} onClick={() => setTab("timetable")} />
        <KpiCard label="Confirmed Regs" value={s(overview.completed_registrations, "0")} sub={`${s(overview.pending_registrations, "0")} pending payment`} icon={<CheckCircle2 size={16} />} onClick={() => setTab("registration")} />
        <KpiCard label="Eligibility Status" value={s(overview.eligibility_status)} sub="Attendance + Accountant check" tone={overview.eligibility_status === "All Clear" ? "success" : "danger"} icon={<ShieldCheck size={16} />} onClick={() => setTab("eligibility")} />
        <KpiCard label="Hall Tickets" value={s(overview.hall_tickets_available, "0")} sub="Released & downloadable" icon={<Ticket size={16} />} onClick={() => setTab("hall_tickets")} />
        <KpiCard label="Post-Exam Requests" value={s(overview.pending_applications, "0")} sub="Revaluation / supplementary" icon={<RefreshCw size={16} />} onClick={() => setTab("post_exam")} />
        <KpiCard label="Completed Exams" value={s(overview.completed_exams, "0")} sub={`${s(overview.published_results, "0")} semesters published`} icon={<Award size={16} />} onClick={() => setTab("requests")} />
      </section>

      {/* Portal Section Navigation Tabs */}
      <div className="card" style={{ padding: 10, display: "flex", flexWrap: "wrap", gap: 6 }}>
        {(
          [
            ["eligibility", "Eligibility & Notifications"],
            ["registration", "Registration & Fee Payment"],
            ["hall_tickets", "Hall Tickets & Seating"],
            ["timetable", "Published Timetable"],
            ["post_exam", "Revaluation & Supplementary"],
            ["requests", "History & Grievances"],
          ] as [ExamTab, string][]
        ).map(([k, lbl]) => (
          <button
            key={k}
            type="button"
            className={`btn btn-sm ${tab === k ? "btn-primary" : "btn-outline"}`}
            onClick={() => setTab(k)}
          >
            {lbl}
          </button>
        ))}
      </div>

      {/* TAB 1: ELIGIBILITY & OFFICIAL NOTIFICATIONS */}
      {tab === "eligibility" && <EligibilityTab eligibility={eligibility} notifications={notifications} />}

      {/* TAB 2: EXAMINATION REGISTRATION & FEE PAYMENTS */}
      {tab === "registration" && (
        <div className="stack" style={{ gap: 16 }}>
          <SectionCard
            title="Examination Subject Registration"
            subtitle="Only eligible subjects from your enrolled semester can be registered when Examination Controller opens a window"
          >
            {availableSubjects.length === 0 ? (
              <p className="text-muted" style={{ margin: 0 }}>All enrolled semester subjects are already registered.</p>
            ) : (
              <form onSubmit={submitExamRegistration} className="stack" style={{ gap: 12 }}>
                <div className="field" style={{ maxWidth: 360 }}>
                  <label>Active Examination Cycle</label>
                  <select value={regCycle} onChange={(e) => setRegCycle(e.target.value)}>
                    {openCycles.map((c) => <option key={s(c.id)} value={s(c.id)}>{s(c.name)} (closes {s(c.reg_close)})</option>)}
                  </select>
                </div>

                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Select</th>
                        <th>Subject</th>
                        <th>Type</th>
                        <th>Fee</th>
                        <th>Eligibility</th>
                      </tr>
                    </thead>
                    <tbody>
                      {availableSubjects.map((a) => {
                        const code = s(a.subject_code);
                        const canSelect = Boolean(a.attendance_eligible);
                        return (
                          <tr key={code}>
                            <td>
                              <input
                                type="checkbox"
                                disabled={!canSelect}
                                checked={selectedCodes.includes(code)}
                                onChange={() => toggleCode(code)}
                              />
                            </td>
                            <td><strong>{code}</strong> · {s(a.subject_name)}</td>
                            <td><span className="badge">{s(a.subject_type)}</span></td>
                            <td className="tabular">{fmtMoney(Number(a.exam_fee ?? 500))}</td>
                            <td>
                              <StatusBadge value={a.status} />
                              <div className="text-muted" style={{ fontSize: 11.5 }}>{s(a.reason)}</div>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>

                <div className="row" style={{ justifyContent: "flex-end" }}>
                  <button type="submit" className="btn btn-primary btn-sm" disabled={busy || eligibleOpen.length === 0 || selectedCodes.length === 0}>
                    {busy ? "Submitting..." : `Register Selected Subjects (${selectedCodes.length})`}
                  </button>
                </div>
              </form>
            )}
          </SectionCard>

          <SectionCard title={`My Examination Registrations (${registrations.length})`} subtitle="Confirmed automatically upon Accountant/gateway verification">
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Reg ID</th>
                    <th>Subject</th>
                    <th>Cycle</th>
                    <th>Fee</th>
                    <th>Payment Status</th>
                    <th>Registration Status</th>
                  </tr>
                </thead>
                <tbody>
                  {registrations.map((r) => (
                    <tr key={s(r.id)}>
                      <td><strong>{s(r.id)}</strong></td>
                      <td>{s(r.subject_code)} · {s(r.subject_name)}</td>
                      <td>{s(r.cycle_id)}</td>
                      <td className="tabular">{fmtMoney(Number(r.fee_amount ?? 0))}</td>
                      <td><StatusBadge value={r.payment_status} /></td>
                      <td><StatusBadge value={r.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </SectionCard>

          <SectionCard
            title="Examination Fee Ledger & Gateway Payment"
            subtitle="Payments are verified server-side before unlocking registration confirmation & hall tickets"
            action={<span className="badge">Outstanding: {fmtMoney(Number(feeLedger.total_due ?? 0))}</span>}
          >
            <div className="table-wrap" style={{ marginBottom: 14 }}>
              <table>
                <thead>
                  <tr>
                    <th>Invoice ID</th>
                    <th>Fee Head</th>
                    <th>Total</th>
                    <th>Paid</th>
                    <th>Due</th>
                    <th>Status</th>
                    <th style={{ textAlign: "right" }}>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {feeItems.map((f) => {
                    const due = Number(f.amount ?? 0) - Number(f.paid ?? 0);
                    return (
                      <tr key={s(f.id)}>
                        <td><strong>{s(f.id)}</strong></td>
                        <td>{s(f.head)}</td>
                        <td className="tabular">{fmtMoney(Number(f.amount ?? 0))}</td>
                        <td className="tabular">{fmtMoney(Number(f.paid ?? 0))}</td>
                        <td className="tabular">{fmtMoney(due)}</td>
                        <td><StatusBadge value={f.status} /></td>
                        <td style={{ textAlign: "right" }}>
                          {due > 0 ? (
                            <button type="button" className="btn btn-sm btn-primary" onClick={() => setPayFee(f)}>
                              <CreditCard size={13} /> Pay Now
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

            <strong style={{ fontSize: 13, display: "block", marginBottom: 8 }}>Recent Examination Payment Transactions</strong>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Txn ID</th>
                    <th>Date</th>
                    <th>Category</th>
                    <th>Method</th>
                    <th>Amount</th>
                    <th>Status</th>
                    <th>Receipt</th>
                  </tr>
                </thead>
                <tbody>
                  {txns.map((t) => (
                    <tr key={s(t.id)}>
                      <td><strong>{s(t.id)}</strong></td>
                      <td className="tabular">{s(t.date)}</td>
                      <td>{s(t.category)}</td>
                      <td>{s(t.method)}</td>
                      <td className="tabular">{fmtMoney(Number(t.amount ?? 0))}</td>
                      <td><StatusBadge value={t.status} /></td>
                      <td className="tabular">{s(t.receipt_no, "Pending")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </SectionCard>
        </div>
      )}

      {/* TAB 3: HALL TICKETS & SEATING */}
      {tab === "hall_tickets" && (
        <HallTicketsTab hallTickets={hallTickets} seating={seating} onView={(ht) => setViewHt(ht)} />
      )}

      {/* TAB 4: PUBLISHED TIMETABLE */}
      {tab === "timetable" && (
        <SectionCard
          title={`Official Examination Timetable (Version v${s(data.timetable_version, "1")})`}
          subtitle="Published & maintained by Examination Controller; rescheduled slots are highlighted"
          action={
            <div className="row" style={{ gap: 8 }}>
              <select value={ttFilter} onChange={(e) => setTtFilter(e.target.value)} style={{ padding: "4px 8px", borderRadius: 6, border: "1px solid var(--color-border)" }}>
                <option value="ALL">All Types</option>
                <option value="Semester-End Regular">Regular</option>
                <option value="Practical">Practical</option>
                <option value="Supplementary">Supplementary</option>
              </select>
              <button type="button" className="btn btn-sm btn-outline" onClick={downloadTimetableCsv}>
                <Download size={13} /> Download CSV
              </button>
              <button type="button" className="btn btn-sm btn-outline" onClick={() => window.print()}>
                <Printer size={13} /> Print
              </button>
            </div>
          }
        >
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Date & Day</th>
                  <th>Subject</th>
                  <th>Type</th>
                  <th>Session & Time</th>
                  <th>Reporting</th>
                  <th>Duration</th>
                  <th>Instructions</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {filteredTimetable.map((t) => (
                  <tr key={s(t.id)}>
                    <td className="tabular">{s(t.date)} ({s(t.day)})</td>
                    <td><strong>{s(t.subject_code)}</strong> · {s(t.subject_name)}</td>
                    <td><span className="badge">{s(t.exam_type)}</span></td>
                    <td className="tabular">{s(t.session)} · {s(t.start_time)}–{s(t.end_time)}</td>
                    <td className="tabular">{s(t.reporting_time)}</td>
                    <td>{s(t.duration)}</td>
                    <td className="text-muted" style={{ fontSize: 12 }}>{s(t.instructions)}</td>
                    <td><StatusBadge value={t.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>
      )}

      {/* TAB 5: REVALUATION & SUPPLEMENTARY */}
      {tab === "post_exam" && (
        <div className="stack" style={{ gap: 16 }}>
          <SectionCard
            title="Revaluation, Recounting & Answer Script Photocopy"
            subtitle={`Application deadline: ${s(revConfig.deadline)} · Window: ${revConfig.window_open ? "Open" : "Closed"}`}
          >
            <form onSubmit={submitRevaluation} className="card stack" style={{ padding: 14, background: "var(--color-bg)", marginBottom: 14 }}>
              <div className="form-grid">
                <div className="field">
                  <label>Published Subject</label>
                  <select value={revCode} onChange={(e) => setRevCode(e.target.value)}>
                    {revPublished.map((h) => (
                      <option key={s(h.subject_code)} value={s(h.subject_code)}>
                        {s(h.subject_code)} – {s(h.subject_name)} (Marks: {s(h.marks)}/{s(h.max_marks)}, Grade {s(h.grade)})
                      </option>
                    ))}
                  </select>
                </div>
                <div className="field">
                  <label>Service Type & Fee</label>
                  <select value={revType} onChange={(e) => setRevType(e.target.value)}>
                    <option value="Revaluation">Revaluation ({fmtMoney(Number(revConfig.revaluation_fee ?? 1000))})</option>
                    <option value="Recounting">Recounting ({fmtMoney(Number(revConfig.recounting_fee ?? 500))})</option>
                    <option value="Photocopy">Answer-Script Photocopy ({fmtMoney(Number(revConfig.photocopy_fee ?? 600))})</option>
                    <option value="Result Discrepancy">Result Discrepancy</option>
                  </select>
                </div>
                <div className="field">
                  <label>Justification / Remarks</label>
                  <input value={revReason} onChange={(e) => setRevReason(e.target.value)} placeholder="Optional details for evaluator..." />
                </div>
              </div>
              <div className="row" style={{ justifyContent: "flex-end" }}>
                <button type="submit" className="btn btn-sm btn-primary" disabled={busy || !revConfig.window_open}>
                  Apply for {revType}
                </button>
              </div>
            </form>

            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Request ID</th>
                    <th>Subject</th>
                    <th>Service</th>
                    <th>Fee Verified</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {revRequests.map((rv) => (
                    <tr key={s(rv.id)}>
                      <td><strong>{s(rv.id)}</strong></td>
                      <td>{s(rv.subject_code)}</td>
                      <td>{s(rv.service_type, "Revaluation")}</td>
                      <td><StatusBadge value={rv.fee_verified ? "Verified" : "Pending"} /></td>
                      <td><StatusBadge value={rv.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </SectionCard>

          <SectionCard
            title="Supplementary Examination Registration (Published Backlogs)"
            subtitle={`Deadline: ${s(supConfig.deadline)} · Fee: ${fmtMoney(Number(supConfig.fee_per_subject ?? 1200))} per subject`}
          >
            {backlogs.length === 0 ? (
              <p className="text-muted" style={{ margin: 0 }}>No published backlog subjects requiring supplementary registration.</p>
            ) : (
              <form onSubmit={submitSupplementary} className="stack" style={{ gap: 10 }}>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Select</th>
                        <th>Subject</th>
                        <th>Semester</th>
                        <th>Published Marks / Grade</th>
                        <th>Sup Fee</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {backlogs.map((b) => {
                        const code = s(b.subject_code);
                        const already = supRegs.some((sr) => s(sr.subject_code) === code);
                        return (
                          <tr key={code}>
                            <td>
                              <input
                                type="checkbox"
                                disabled={already}
                                checked={supSelected.includes(code)}
                                onChange={() => setSupSelected((p) => (p.includes(code) ? p.filter((x) => x !== code) : [...p, code]))}
                              />
                            </td>
                            <td><strong>{code}</strong> · {s(b.subject_name)}</td>
                            <td>Sem {s(b.semester)}</td>
                            <td className="tabular">{s(b.marks)}/{s(b.max_marks)} (Grade {s(b.grade)})</td>
                            <td className="tabular">{fmtMoney(Number(supConfig.fee_per_subject ?? 1200))}</td>
                            <td><StatusBadge value={already ? "Registered" : "Eligible Backlog"} /></td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                <div className="row" style={{ justifyContent: "flex-end" }}>
                  <button type="submit" className="btn btn-sm btn-primary" disabled={busy || supSelected.length === 0}>
                    Register Supplementary Exam
                  </button>
                </div>
              </form>
            )}
          </SectionCard>
        </div>
      )}

      {/* TAB 6: HISTORY & GRIEVANCES */}
      {tab === "requests" && (
        <RequestsTab history={history} grievances={grievances} onUpdated={onUpdated} onError={setErrMsg} />
      )}

      {/* Payment Modal (Server-Verified) */}
      <Modal open={!!payFee} title={payFee ? `Pay ${s(payFee.head)}` : "Examination Payment"} onClose={() => setPayFee(null)}>
        {payFee && (
          <form onSubmit={executePayment} className="stack">
            <div className="kv-grid">
              <div><div className="kv-key">Invoice ID</div><div className="kv-val">{s(payFee.id)}</div></div>
              <div><div className="kv-key">Amount Payable</div><div className="kv-val">{fmtMoney(Number(payFee.amount ?? 0) - Number(payFee.paid ?? 0))}</div></div>
            </div>
            <div className="field">
              <label>Payment Method</label>
              <select value={payMethod} onChange={(e) => setPayMethod(e.target.value as "UPI" | "Card" | "NetBanking")}>
                <option value="UPI">UPI</option>
                <option value="Card">Debit / Credit Card</option>
                <option value="NetBanking">NetBanking</option>
              </select>
            </div>
            <div className="field">
              <label>Gateway Verification Test Mode</label>
              <select value={payOutcome} onChange={(e) => setPayOutcome(e.target.value as "Success" | "Failed")}>
                <option value="Success">Verify Settlement (Standard)</option>
                <option value="Failed">Simulate Gateway Failure</option>
              </select>
            </div>
            <div className="row" style={{ justifyContent: "flex-end" }}>
              <button type="button" className="btn btn-sm" onClick={() => setPayFee(null)}>Cancel</button>
              <button type="submit" className="btn btn-sm btn-primary" disabled={busy}>
                {busy ? "Verifying..." : "Proceed to Gateway"}
              </button>
            </div>
          </form>
        )}
      </Modal>

      {/* Hall Ticket Modal */}
      <Modal open={!!viewHt} title={viewHt ? `Hall Ticket · ${s(viewHt.id)}` : "Hall Ticket"} onClose={() => setViewHt(null)}>
        {viewHt && (
          <div className="stack" style={{ gap: 12 }}>
            <div className="row">
              <strong>{s(viewHt.session_name)}</strong>
              <StatusBadge value={viewHt.status} />
            </div>
            <p className="text-muted" style={{ margin: 0, fontSize: 12.5 }}>{s(viewHt.instructions)}</p>
            <strong style={{ fontSize: 13 }}>Registered Subjects</strong>
            <div className="stack" style={{ gap: 6 }}>
              {(Array.isArray(viewHt.registered_subjects) ? (viewHt.registered_subjects as Record<string, unknown>[]) : []).map((rs) => (
                <div key={s(rs.id)} className="list-item">
                  <span><strong>{s(rs.subject_code)}</strong> · {s(rs.subject_name)}</span>
                  <StatusBadge value={rs.status} />
                </div>
              ))}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
