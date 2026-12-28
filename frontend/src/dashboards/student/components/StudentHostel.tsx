"use client";

import React, { useState } from "react";
import {
  AlertTriangle,
  BedDouble,
  Building2,
  CheckCircle2,
  CreditCard,
  Download,
  RefreshCw,
  Utensils,
  Wallet,
} from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { fmtMoney, KpiCard, Modal, SectionCard, StatusBadge } from "@/components/ui/Primitives";

interface StudentHostelProps {
  data: Record<string, unknown>;
  onUpdated: (msg: string) => void;
  navigate: (mod: string) => void;
}

const LEAVE_TYPES = ["Day Leave", "Overnight Leave", "Weekend Leave", "Vacation Leave", "Emergency Leave"];
const CHANGE_TYPES = ["Room Change Request", "Roommate Request", "Block Change Request", "Hostel Change Request"];
const COMPLAINT_CATEGORIES = ["Electrical Issue", "Plumbing Problem", "Water Supply", "Furniture Damage", "Internet / Wi-Fi", "Room Cleanliness", "Washroom Maintenance", "Security Concern", "Mess Complaint"];

function s(v: unknown, fallback = "—"): string {
  if (v === null || v === undefined || v === "") return fallback;
  return String(v);
}

export default function StudentHostel({ data, onUpdated, navigate }: StudentHostelProps) {
  const overview = (data.overview || {}) as Record<string, unknown>;
  const student = (data.student || {}) as Record<string, unknown>;
  const alloc = (data.allocation || null) as Record<string, unknown> | null;
  const block = (data.block || null) as Record<string, unknown> | null;
  const blocks = (Array.isArray(data.blocks) ? data.blocks : []) as Record<string, unknown>[];
  const applications = (Array.isArray(data.applications) ? data.applications : []) as Record<string, unknown>[];
  const mess = (data.mess || {}) as Record<string, unknown>;
  const messMenu = (Array.isArray(mess.weekly_menu) ? mess.weekly_menu : []) as Record<string, unknown>[];
  const messFeedback = (Array.isArray(data.mess_feedback) ? data.mess_feedback : []) as Record<string, unknown>[];
  const leaves = (Array.isArray(data.leaves) ? data.leaves : []) as Record<string, unknown>[];
  const changeRequests = (Array.isArray(data.change_requests) ? data.change_requests : []) as Record<string, unknown>[];
  const complaints = (Array.isArray(data.complaints) ? data.complaints : []) as Record<string, unknown>[];
  const notices = (Array.isArray(data.notices) ? data.notices : []) as Record<string, unknown>[];
  const history = (Array.isArray(data.history) ? data.history : []) as Record<string, unknown>[];
  const feeAccount = (data.fee_account || {}) as Record<string, unknown>;

  // Apply modal
  const [applyOpen, setApplyOpen] = useState(false);
  const [appBlockId, setAppBlockId] = useState<string>(s(blocks[0]?.id, "HB-A"));
  const [appRoomType, setAppRoomType] = useState("Double");
  const [appCheckIn, setAppCheckIn] = useState("2027-01-02");
  const [appReason, setAppReason] = useState("");

  // Hostel Outpass / Leave form
  const [lvType, setLvType] = useState(LEAVE_TYPES[0]);
  const [lvFrom, setLvFrom] = useState("2026-12-28");
  const [lvTo, setLvTo] = useState("2026-12-29");
  const [lvDep, setLvDep] = useState("05:00 PM");
  const [lvRet, setLvRet] = useState("08:00 PM");
  const [lvDest, setLvDest] = useState("");
  const [lvReason, setLvReason] = useState("");

  // Change request & Maintenance complaint forms
  const [chgType, setChgType] = useState(CHANGE_TYPES[0]);
  const [chgTarget, setChgTarget] = useState("");
  const [chgReason, setChgReason] = useState("");

  const [cmpCat, setCmpCat] = useState(COMPLAINT_CATEGORIES[0]);
  const [cmpPrio, setCmpPrio] = useState("Normal");
  const [cmpDesc, setCmpDesc] = useState("");

  // Mess feedback
  const [mfCat, setMfCat] = useState("Food Quality");
  const [mfComment, setMfComment] = useState("");

  const [busy, setBusy] = useState(false);
  const [errMsg, setErrMsg] = useState("");

  async function submitHostelApp(e: React.FormEvent) {
    e.preventDefault();
    setErrMsg("");
    setBusy(true);
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/hostel/apply", {
        method: "POST",
        body: JSON.stringify({ block_id: appBlockId, room_type: appRoomType, check_in_date: appCheckIn, reason: appReason }),
      });
      setApplyOpen(false);
      setAppReason("");
      onUpdated(res.message || "Hostel application submitted.");
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "Could not submit hostel application.");
    } finally {
      setBusy(false);
    }
  }

  async function submitHostelLeave(e: React.FormEvent) {
    e.preventDefault();
    setErrMsg("");
    setBusy(true);
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/hostel/leaves", {
        method: "POST",
        body: JSON.stringify({
          leave_type: lvType,
          from_date: lvFrom,
          to_date: lvTo,
          departure_time: lvDep,
          expected_return_time: lvRet,
          destination: lvDest,
          reason: lvReason,
        }),
      });
      setLvReason("");
      setLvDest("");
      onUpdated(res.message || "Hostel leave request submitted.");
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "Failed to submit hostel leave.");
    } finally {
      setBusy(false);
    }
  }

  async function submitChange(e: React.FormEvent) {
    e.preventDefault();
    setErrMsg("");
    setBusy(true);
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/hostel/change-request", {
        method: "POST",
        body: JSON.stringify({ request_type: chgType, requested_change: chgTarget, reason: chgReason }),
      });
      setChgTarget("");
      setChgReason("");
      onUpdated(res.message || "Room change request submitted.");
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "Failed to submit change request.");
    } finally {
      setBusy(false);
    }
  }

  async function submitComplaint(e: React.FormEvent) {
    e.preventDefault();
    setErrMsg("");
    setBusy(true);
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/hostel/complaints", {
        method: "POST",
        body: JSON.stringify({ category: cmpCat, description: cmpDesc, priority: cmpPrio }),
      });
      setCmpDesc("");
      onUpdated(res.message || "Hostel maintenance ticket logged.");
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "Failed to submit complaint.");
    } finally {
      setBusy(false);
    }
  }

  async function submitMessFeedback(e: React.FormEvent) {
    e.preventDefault();
    setErrMsg("");
    setBusy(true);
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/hostel/mess-feedback", {
        method: "POST",
        body: JSON.stringify({ category: mfCat, rating: 4, comments: mfComment }),
      });
      setMfComment("");
      onUpdated(res.message || "Mess feedback submitted.");
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "Failed to submit feedback.");
    } finally {
      setBusy(false);
    }
  }

  async function acknowledgeNotice(nid: string) {
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>(`/api/student/hostel/notices/${nid}/acknowledge`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      onUpdated(res.message || "Notice acknowledged.");
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "Could not acknowledge.");
    }
  }

  function downloadAllocationLetter() {
    if (!alloc || !block) return;
    const text = [
      "HOSTEL ROOM ALLOCATION LETTER — CAMPUS MANAGEMENT SYSTEM",
      `Reference: ${s(alloc.allocation_letter_ref)}`,
      `Resident: ${s(student.name)} (${s(student.roll_no)}) | ${s(student.course)}`,
      `Hostel: ${s(block.name)} (${s(block.category)})`,
      `Floor: ${s(alloc.floor)} | Room: ${s(alloc.room_no)} | Bed: ${s(alloc.bed)} (${s(alloc.room_type)})`,
      `Check-in: ${s(alloc.check_in_date)} | Expected Check-out: ${s(alloc.expected_checkout)}`,
      `Warden: ${s(block.warden)} (${s(block.contact)})`,
    ].join("\n");
    const blob = new Blob([text], { type: "text/plain;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${s(alloc.allocation_letter_ref, "hostel_allotment")}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  }

  const timings = (mess.timings || {}) as Record<string, unknown>;

  return (
    <div className="stack" style={{ gap: 18 }}>
      <div className="cms-page-head">
        <div>
          <h1 className="page-title">Hostel Management</h1>
          <p className="text-muted" style={{ margin: "2px 0 0" }}>
            Room allocation details, published facilities, mess schedule, Accountant hostel fees, outpass & maintenance tickets
          </p>
        </div>
        <div className="row" style={{ gap: 8 }}>
          <StatusBadge value={overview.status || "Not Applied"} />
          {!alloc && (
            <button type="button" className="btn btn-primary btn-sm" onClick={() => setApplyOpen(true)}>
              <Building2 size={14} /> Apply for Hostel
            </button>
          )}
        </div>
      </div>

      {errMsg && (
        <div className="alert alert-err" role="alert">
          <span>{errMsg}</span>
          <button type="button" className="btn btn-sm" onClick={() => setErrMsg("")}>Dismiss</button>
        </div>
      )}

      {/* A. Hostel Overview */}
      <section className="kpi-grid">
        <KpiCard label="Hostel Status" value={s(overview.status)} sub={s(overview.assigned_hostel)} tone={overview.status === "Active" ? "success" : "default"} icon={<Building2 size={16} />} />
        <KpiCard label="Block & Room" value={alloc ? s(alloc.room_no) : "—"} sub={s(overview.room_display)} icon={<BedDouble size={16} />} />
        <KpiCard label="Room Type" value={s(overview.room_type)} sub={alloc ? `Occupancy ${s(alloc.current_occupancy)}/${s(alloc.room_capacity)}` : "—"} icon={<BedDouble size={16} />} />
        <KpiCard label="Hostel Fee" value={s(overview.fee_status)} sub={`Due: ${fmtMoney(Number(feeAccount.outstanding ?? 0))}`} tone={Number(feeAccount.outstanding ?? 0) > 0 ? "danger" : "success"} icon={<Wallet size={16} />} />
        <KpiCard label="Mess & Outpass" value={s(overview.mess_status)} sub={`Leave: ${s(overview.upcoming_leave)}`} icon={<Utensils size={16} />} />
      </section>

      {/* B & E. My Hostel & Room Allocation Details */}
      {alloc && block ? (
        <SectionCard
          title="My Room Allocation Details"
          subtitle="Official accommodation assigned by Hostel Warden"
          action={
            <button type="button" className="btn btn-sm btn-outline" onClick={downloadAllocationLetter}>
              <Download size={13} /> Allocation Letter
            </button>
          }
        >
          <div className="kv-grid">
            <div><div className="kv-key">Resident Student</div><div className="kv-val">{s(student.name)} ({s(student.roll_no)})</div></div>
            <div><div className="kv-key">Guardian Contact</div><div className="kv-val">{s(student.guardian_contact)}</div></div>
            <div><div className="kv-key">Hostel Name & Type</div><div className="kv-val">{s(block.name)} ({s(block.category)})</div></div>
            <div><div className="kv-key">Floor / Room / Bed</div><div className="kv-val">{s(alloc.floor)} · Room <strong>{s(alloc.room_no)}</strong> · Bed {s(alloc.bed)}</div></div>
            <div><div className="kv-key">Room Type & Occupancy</div><div className="kv-val">{s(alloc.room_type)} ({s(alloc.current_occupancy)}/{s(alloc.room_capacity)} occupied)</div></div>
            <div><div className="kv-key">Check-in / Check-out</div><div className="kv-val">{s(alloc.check_in_date)} to {s(alloc.expected_checkout)}</div></div>
            <div><div className="kv-key">Hostel Warden</div><div className="kv-val">{s(block.warden)} ({s(block.contact)})</div></div>
            <div><div className="kv-key">Allocation Status</div><div className="kv-val"><StatusBadge value={alloc.status} /></div></div>
          </div>
        </SectionCard>
      ) : (
        <SectionCard title="No Hostel Room Allocated" subtitle="Select a hostel block below to submit an application">
          <button type="button" className="btn btn-primary btn-sm" onClick={() => setApplyOpen(true)}>Apply for Hostel</button>
        </SectionCard>
      )}

      {/* C. Published Hostel Facilities & Info */}
      <SectionCard title={`Published Hostel Facilities (${blocks.length})`} subtitle="Configured & managed by Hostel Administration">
        <div className="grid-2" style={{ gap: 14 }}>
          {blocks.map((b) => {
            const avail = Math.max(0, Number(b.total_beds ?? 0) - Number(b.occupied_beds ?? 0));
            const facs = Array.isArray(b.facilities) ? (b.facilities as string[]) : [];
            return (
              <div key={s(b.id)} className="card" style={{ padding: 14, background: "var(--color-bg)" }}>
                <div className="row" style={{ marginBottom: 6 }}>
                  <strong>{s(b.name)}</strong>
                  <span className="badge tabular">{avail} / {s(b.total_beds)} beds available</span>
                </div>
                <div className="text-muted" style={{ fontSize: 12, marginBottom: 8 }}>
                  {s(b.location)} · Warden: {s(b.warden)} ({s(b.contact)})<br />
                  {s(b.timings)} · Rules: {s(b.rules)}
                </div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
                  {facs.map((f) => <span key={f} className="badge">{f}</span>)}
                </div>
              </div>
            );
          })}
        </div>
      </SectionCard>

      {/* F & G. Hostel Fees (Accountant) & Mess Schedule */}
      <div className="grid-2">
        <SectionCard
          title="Hostel Fees & Payments"
          subtitle="Unified with the central Accountant module"
          action={
            <button type="button" className="btn btn-sm btn-primary" onClick={() => navigate("Fees and Payments")}>
              <CreditCard size={13} /> Fees & Receipts
            </button>
          }
        >
          <div className="kv-grid" style={{ marginBottom: 12 }}>
            <div><div className="kv-key">Total Hostel Fee</div><div className="kv-val tabular">{fmtMoney(Number(feeAccount.total ?? 0))}</div></div>
            <div><div className="kv-key">Paid</div><div className="kv-val tabular">{fmtMoney(Number(feeAccount.paid ?? 0))}</div></div>
            <div><div className="kv-key">Outstanding</div><div className="kv-val tabular">{fmtMoney(Number(feeAccount.outstanding ?? 0))}</div></div>
          </div>
          <div className="stack" style={{ gap: 6 }}>
            <strong style={{ fontSize: 13 }}>Applications ({applications.length})</strong>
            {applications.map((a) => (
              <div key={s(a.id)} className="list-item" style={{ padding: "8px 10px" }}>
                <span><strong>{s(a.id)}</strong> · {s(a.block_id)} ({s(a.room_type)})</span>
                <StatusBadge value={a.status} />
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard title={`Mess Schedule · ${s(mess.mess_name, "Dining Hall")}`} subtitle="Published timings & weekly menu">
          <div className="kv-grid" style={{ marginBottom: 10 }}>
            <div><div className="kv-key">Breakfast</div><div className="kv-val">{s(timings.breakfast)}</div></div>
            <div><div className="kv-key">Lunch</div><div className="kv-val">{s(timings.lunch)}</div></div>
            <div><div className="kv-key">Snacks</div><div className="kv-val">{s(timings.snacks)}</div></div>
            <div><div className="kv-key">Dinner</div><div className="kv-val">{s(timings.dinner)}</div></div>
          </div>
          {messMenu.length > 0 && (
            <div className="table-wrap" style={{ maxHeight: 170, overflowY: "auto" }}>
              <table>
                <thead><tr><th>Day</th><th>Breakfast</th><th>Lunch</th><th>Dinner</th></tr></thead>
                <tbody>
                  {messMenu.map((m) => (
                    <tr key={s(m.day)}>
                      <td><strong>{s(m.day)}</strong></td>
                      <td>{s(m.breakfast)}</td>
                      <td>{s(m.lunch)}</td>
                      <td>{s(m.dinner)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <form onSubmit={submitMessFeedback} className="row" style={{ gap: 6, marginTop: 10 }}>
            <select value={mfCat} onChange={(e) => setMfCat(e.target.value)} style={{ padding: "4px 8px", borderRadius: 6, border: "1px solid var(--color-border)" }}>
              <option value="Food Quality">Food Quality</option>
              <option value="Cleanliness">Cleanliness</option>
              <option value="Meal Timing">Meal Timing</option>
            </select>
            <input value={mfComment} onChange={(e) => setMfComment(e.target.value)} placeholder="Mess feedback..." style={{ flex: 1, height: 32, padding: "0 8px", borderRadius: 6, border: "1px solid var(--color-border)" }} required />
            <button type="submit" className="btn btn-sm btn-outline" disabled={busy}>Send ({messFeedback.length})</button>
          </form>
        </SectionCard>
      </div>

      {/* H. Hostel Outpass / Leave Management (Warden Approved) */}
      <SectionCard title={`Hostel Outpass & Leave Requests (${leaves.length})`} subtitle="Separate from academic attendance; approved strictly by Hostel Warden">
        <form onSubmit={submitHostelLeave} className="card stack" style={{ padding: 14, background: "var(--color-bg)", marginBottom: 14 }}>
          <div className="form-grid">
            <div className="field">
              <label>Hostel Leave Type</label>
              <select value={lvType} onChange={(e) => setLvType(e.target.value)}>
                {LEAVE_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>
            <div className="field"><label>From Date</label><input type="date" value={lvFrom} onChange={(e) => setLvFrom(e.target.value)} required /></div>
            <div className="field"><label>To Date</label><input type="date" value={lvTo} onChange={(e) => setLvTo(e.target.value)} required /></div>
            <div className="field"><label>Departure Time</label><input value={lvDep} onChange={(e) => setLvDep(e.target.value)} /></div>
            <div className="field"><label>Expected Return</label><input value={lvRet} onChange={(e) => setLvRet(e.target.value)} /></div>
            <div className="field"><label>Destination Address</label><input value={lvDest} onChange={(e) => setLvDest(e.target.value)} placeholder="Guardian / home address" /></div>
          </div>
          <div className="row" style={{ gap: 8 }}>
            <input value={lvReason} onChange={(e) => setLvReason(e.target.value)} placeholder="Reason for outpass / leave (min 5 chars)..." style={{ flex: 1, height: 34, padding: "0 10px", borderRadius: 8, border: "1px solid var(--color-border)" }} required />
            <button type="submit" className="btn btn-sm btn-primary" disabled={busy}>Request Outpass</button>
          </div>
        </form>

        <div className="table-wrap">
          <table>
            <thead><tr><th>ID</th><th>Type</th><th>Dates</th><th>Reason</th><th>Warden Notes</th><th>Status</th></tr></thead>
            <tbody>
              {leaves.map((l) => (
                <tr key={s(l.id)}>
                  <td><strong>{s(l.id)}</strong></td>
                  <td>{s(l.leave_type)}</td>
                  <td className="tabular">{s(l.from_date)} to {s(l.to_date)}</td>
                  <td>{s(l.reason)}</td>
                  <td className="text-muted">{s(l.warden_comments)}</td>
                  <td><StatusBadge value={l.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>

      {/* I & J. Room Change Requests + Maintenance Complaints */}
      <div className="grid-2">
        <SectionCard title={`Room / Hostel Change Requests (${changeRequests.length})`} subtitle="Approved by Hostel Warden">
          <form onSubmit={submitChange} className="stack" style={{ gap: 8, marginBottom: 12 }}>
            <div className="form-grid">
              <div className="field">
                <label>Request Type</label>
                <select value={chgType} onChange={(e) => setChgType(e.target.value)}>
                  {CHANGE_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
                </select>
              </div>
              <div className="field"><label>Requested Room / Block</label><input value={chgTarget} onChange={(e) => setChgTarget(e.target.value)} placeholder="e.g. Room A-302 Single" required /></div>
            </div>
            <div className="row" style={{ gap: 8 }}>
              <input value={chgReason} onChange={(e) => setChgReason(e.target.value)} placeholder="Reason (min 8 chars)..." style={{ flex: 1, height: 34, padding: "0 10px", borderRadius: 8, border: "1px solid var(--color-border)" }} required />
              <button type="submit" className="btn btn-sm btn-primary" disabled={busy || !alloc}><RefreshCw size={13} /> Submit</button>
            </div>
          </form>
          {changeRequests.map((cr) => (
            <div key={s(cr.id)} className="list-item" style={{ padding: "8px 10px" }}>
              <span><strong>{s(cr.id)}</strong> · {s(cr.request_type)}: {s(cr.requested_change)}</span>
              <StatusBadge value={cr.status} />
            </div>
          ))}
        </SectionCard>

        <SectionCard title={`Maintenance & Complaints (${complaints.length})`} subtitle="Room auto-filled for assigned Hostel staff">
          <form onSubmit={submitComplaint} className="stack" style={{ gap: 8, marginBottom: 12 }}>
            <div className="form-grid">
              <div className="field">
                <label>Category</label>
                <select value={cmpCat} onChange={(e) => setCmpCat(e.target.value)}>
                  {COMPLAINT_CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
              <div className="field">
                <label>Priority</label>
                <select value={cmpPrio} onChange={(e) => setCmpPrio(e.target.value)}>
                  <option value="Normal">Normal</option>
                  <option value="High">High</option>
                </select>
              </div>
            </div>
            <div className="row" style={{ gap: 8 }}>
              <input value={cmpDesc} onChange={(e) => setCmpDesc(e.target.value)} placeholder="Describe issue in room (min 10 chars)..." style={{ flex: 1, height: 34, padding: "0 10px", borderRadius: 8, border: "1px solid var(--color-border)" }} required />
              <button type="submit" className="btn btn-sm btn-primary" disabled={busy}><AlertTriangle size={13} /> Report</button>
            </div>
          </form>
          {complaints.map((cm) => (
            <div key={s(cm.id)} className="list-item" style={{ padding: "8px 10px" }}>
              <span><strong>{s(cm.id)}</strong> · {s(cm.category)} (Rm {s(cm.room_no)}): {s(cm.staff_response)}</span>
              <StatusBadge value={cm.status} />
            </div>
          ))}
        </SectionCard>
      </div>

      {/* K & L. Notices (Acknowledge) & History */}
      <div className="grid-2">
        <SectionCard title="Hostel Rules & Announcements" subtitle="Published by Hostel Warden">
          <div className="stack" style={{ gap: 8 }}>
            {notices.map((n) => (
              <div key={s(n.id)} className="list-item">
                <div>
                  <strong>{s(n.title)}</strong> <span className="badge">{s(n.category)}</span>
                  <div className="text-muted" style={{ fontSize: 12 }}>{s(n.body)}</div>
                </div>
                {n.acknowledged ? (
                  <span className="pill ok">Acknowledged</span>
                ) : (
                  <button type="button" className="btn btn-sm btn-outline" onClick={() => acknowledgeNotice(s(n.id))}>Acknowledge</button>
                )}
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard title="Hostel History (Read-Only)" subtitle="Previous year allocations & No-Dues">
          {history.map((h) => (
            <div key={s(h.id)} className="list-item">
              <div>
                <strong>{s(h.academic_year)} · {s(h.hostel_name)}</strong>
                <div className="text-muted" style={{ fontSize: 12 }}>{s(h.room_allocation)} · {s(h.check_in)} to {s(h.check_out)}</div>
              </div>
              <StatusBadge value={h.no_dues_status} />
            </div>
          ))}
        </SectionCard>
      </div>

      {/* Apply for Hostel Modal */}
      <Modal open={applyOpen} title="Apply for Hostel Accommodation" onClose={() => setApplyOpen(false)}>
        <form onSubmit={submitHostelApp} className="stack">
          <div className="kv-grid">
            <div><div className="kv-key">Student</div><div className="kv-val">{s(student.name)} ({s(student.roll_no)})</div></div>
            <div><div className="kv-key">Guardian Contact</div><div className="kv-val">{s(student.guardian_contact)}</div></div>
          </div>
          <div className="form-grid">
            <div className="field">
              <label>Preferred Hostel</label>
              <select value={appBlockId} onChange={(e) => setAppBlockId(e.target.value)}>
                {blocks.map((b) => <option key={s(b.id)} value={s(b.id)}>{s(b.name)}</option>)}
              </select>
            </div>
            <div className="field">
              <label>Room Type</label>
              <select value={appRoomType} onChange={(e) => setAppRoomType(e.target.value)}>
                <option value="Single">Single</option>
                <option value="Double">Double</option>
                <option value="Triple">Triple</option>
              </select>
            </div>
            <div className="field">
              <label>Requested Check-in Date</label>
              <input type="date" value={appCheckIn} onChange={(e) => setAppCheckIn(e.target.value)} required />
            </div>
          </div>
          <div className="field">
            <label>Reason / Distance Notes</label>
            <input value={appReason} onChange={(e) => setAppReason(e.target.value)} placeholder="Residential distance or medical notes..." />
          </div>
          <div className="row" style={{ justifyContent: "flex-end" }}>
            <button type="button" className="btn btn-sm" onClick={() => setApplyOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-sm btn-primary" disabled={busy}>
              <CheckCircle2 size={13} /> Submit Application
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
