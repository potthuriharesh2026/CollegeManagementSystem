"use client";

import React, { useState } from "react";
import { Check, RotateCcw, Send, XCircle } from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { SectionCard, StatusBadge } from "@/components/ui/Primitives";

interface Props {
  role: string;
  queue: Record<string, unknown>[];
  myRequests: Record<string, unknown>[];
  onChanged: (msg: string) => void;
}

const REQUEST_TYPES_BY_ROLE: Record<string, { value: string; label: string }[]> = {
  student: [
    { value: "attendance_correction", label: "Attendance Correction (Faculty / HOD)" },
    { value: "bonafide_certificate", label: "Bonafide Certificate (Student Section)" },
    { value: "transfer_certificate", label: "Transfer Certificate (Student Sec → Accountant → Principal)" },
    { value: "profile_change", label: "Profile Change (Student Section)" },
    { value: "grievance", label: "Grievance (HOD → Principal)" },
    { value: "hostel_room", label: "Hostel Room (Warden)" },
    { value: "hostel_outpass", label: "Hostel Outpass (Warden)" },
    { value: "transport_pass", label: "Transport Pass (Transport In-charge)" },
    { value: "fee_concession", label: "Fee Concession (Accountant → Principal)" },
    { value: "library_fine_waiver", label: "Library Fine Waiver (Librarian → Principal)" },
    { value: "revaluation", label: "Revaluation (Exam Controller)" },
    { value: "maintenance_complaint", label: "Maintenance Complaint" },
  ],
  faculty: [
    { value: "faculty_leave", label: "Faculty Leave (HOD / Principal if >3 days)" },
    { value: "timetable_change", label: "Timetable Change (HOD → Academic Admin)" },
    { value: "library_fine_waiver", label: "Library Fine Waiver (Librarian → Principal)" },
    { value: "maintenance_complaint", label: "Maintenance Complaint" },
  ],
  parent: [{ value: "parent_request", label: "Parent Request (HOD)" }],
  hod: [
    { value: "purchase_resource", label: "Purchase / Resource (Principal → Accountant)" },
    { value: "maintenance_complaint", label: "Maintenance Complaint" },
  ],
  library: [
    { value: "purchase_resource", label: "Library Purchase (Principal → Accountant)" },
    { value: "maintenance_complaint", label: "Maintenance Complaint" },
  ],
  non_teaching_staff: [
    { value: "staff_leave", label: "Staff Leave (Reporting Officer / Principal if >3 days)" },
    { value: "maintenance_complaint", label: "Maintenance Complaint" },
  ],
};

export default function ApprovalPanel({ role, queue, myRequests, onChanged }: Props) {
  const options = REQUEST_TYPES_BY_ROLE[role] || [{ value: "maintenance_complaint", label: "Maintenance Complaint" }];
  const [reqType, setReqType] = useState(options[0].value);
  const [title, setTitle] = useState("");
  const [details, setDetails] = useState("");
  const [days, setDays] = useState("1");
  const [dayLocked, setDayLocked] = useState(false);
  const [reasons, setReasons] = useState<Record<string, string>>({});
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function submitRequest(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      await boltFetch("/api/approvals", {
        method: "POST",
        body: JSON.stringify({
          type: reqType,
          title: title.trim() || reqType.replace(/_/g, " "),
          details: details.trim(),
          days: Number(days) || 1,
          day_locked: dayLocked,
        }),
      });
      setTitle("");
      setDetails("");
      onChanged("Request submitted to approval workflow.");
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : "Failed to submit request");
    } finally {
      setBusy(false);
    }
  }

  async function resubmit(id: string) {
    setErr("");
    try {
      await boltFetch(`/api/approvals/${id}/resubmit`, {
        method: "POST",
        body: JSON.stringify({ details: "Resubmitted after review." }),
      });
      onChanged(`Request ${id} resubmitted with full history kept.`);
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : "Resubmit failed");
    }
  }

  async function decide(id: string, decision: "Approved" | "Rejected" | "Returned") {
    setErr("");
    const reason = (reasons[id] || "").trim();
    if ((decision === "Rejected" || decision === "Returned") && !reason) {
      setErr(`${decision} requires a written reason.`);
      return;
    }
    try {
      await boltFetch(`/api/approvals/${id}/decide`, {
        method: "POST",
        body: JSON.stringify({ decision, reason }),
      });
      onChanged(`Request ${id} marked ${decision}.`);
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : "Decision failed");
    }
  }

  return (
    <SectionCard
      title="Approval Engine & Requests"
      subtitle="Role-scoped multi-step requests with mandatory written reason on rejection or return"
      action={
        <span className="badge tabular">Queue: {queue.length} · Raised: {myRequests.length}</span>
      }
    >
      {err && <div className="alert alert-err" style={{ marginBottom: 14 }}>{err}</div>}

      {queue.length > 0 && (
        <div className="stack" style={{ marginBottom: 20 }}>
          <h3 className="card-title">Pending Decisions ({queue.length})</h3>
          {queue.map((q) => {
            const id = String(q.id);
            const steps = Array.isArray(q.steps) ? (q.steps as string[]).join(" → ") : "";
            return (
              <div key={id} className="list-item" style={{ flexDirection: "column", alignItems: "stretch", gap: 10 }}>
                <div className="row">
                  <div>
                    <strong>{String(q.title)}</strong>{" "}
                    <span className="badge">{String(q.type).replace(/_/g, " ")}</span>
                    <div className="text-muted" style={{ fontSize: 12.5, marginTop: 2 }}>
                      Requested by {String(q.requester_name)} · Step: <strong>{String(q.current_owner)}</strong> ({steps})
                    </div>
                    {q.details ? <div className="text-muted" style={{ fontSize: 12.5 }}>{String(q.details)}</div> : null}
                  </div>
                </div>
                <div className="row" style={{ gap: 8 }}>
                  <input
                    type="text"
                    placeholder="Written reason (required for Return or Reject)"
                    value={reasons[id] || ""}
                    onChange={(e) => setReasons((p) => ({ ...p, [id]: e.target.value }))}
                    style={{ flex: 1, minWidth: 220, height: 34, padding: "0 10px", borderRadius: "var(--radius-md)", border: "1px solid var(--color-border)", fontSize: 13 }}
                  />
                  <button type="button" className="btn btn-sm btn-primary" onClick={() => decide(id, "Approved")}>
                    <Check size={13} /> Approve
                  </button>
                  <button type="button" className="btn btn-sm" onClick={() => decide(id, "Returned")}>
                    <RotateCcw size={13} /> Return
                  </button>
                  <button type="button" className="btn btn-sm btn-danger" onClick={() => decide(id, "Rejected")}>
                    <XCircle size={13} /> Reject
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      <div className="grid-2">
        <div>
          <h3 className="card-title" style={{ marginBottom: 10 }}>Raise New Request</h3>
          <form onSubmit={submitRequest} className="form-grid">
            <div className="field">
              <label>Request Type</label>
              <select value={reqType} onChange={(e) => setReqType(e.target.value)}>
                {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
              </select>
            </div>
            <div className="field">
              <label>Title <span style={{ color: "var(--color-danger)" }}>*</span></label>
              <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Short summary" required />
            </div>
            <div className="field">
              <label>Supporting Details</label>
              <input value={details} onChange={(e) => setDetails(e.target.value)} placeholder="Context or dates" />
            </div>
            {(reqType === "faculty_leave" || reqType === "staff_leave") && (
              <div className="field">
                <label>Leave Days (&gt;3 escalates to Principal)</label>
                <input type="number" min={1} value={days} onChange={(e) => setDays(e.target.value)} />
              </div>
            )}
            {reqType === "attendance_correction" && (
              <div className="field">
                <label>Day Status (&gt;48h Locked)</label>
                <select value={dayLocked ? "true" : "false"} onChange={(e) => setDayLocked(e.target.value === "true")}>
                  <option value="false">Editable (Faculty only)</option>
                  <option value="true">Locked (&gt;48h, Faculty → HOD)</option>
                </select>
              </div>
            )}
            <button type="submit" className="btn btn-primary" disabled={busy}>
              <Send size={13} /> {busy ? "Submitting..." : "Submit Request"}
            </button>
          </form>
        </div>

        <div>
          <h3 className="card-title" style={{ marginBottom: 10 }}>My Request Trail ({myRequests.length})</h3>
          {myRequests.length === 0 ? (
            <p className="text-muted" style={{ margin: 0 }}>No requests submitted by your account yet.</p>
          ) : (
            <div className="stack">
              {myRequests.slice(0, 5).map((r) => {
                const trail = (Array.isArray(r.trail) ? r.trail : []) as Record<string, unknown>[];
                return (
                  <div key={String(r.id)} className="list-item" style={{ flexDirection: "column", alignItems: "stretch", gap: 4 }}>
                    <div className="row">
                      <strong>{String(r.title)}</strong>
                      <StatusBadge value={r.status} />
                    </div>
                    <div className="text-muted" style={{ fontSize: 12 }}>
                      Workflow: {(Array.isArray(r.steps) ? r.steps : []).join(" → ")}
                      {r.current_owner ? ` · Pending at: ${String(r.current_owner)}` : ""}
                    </div>
                    {trail.length > 0 && (
                      <div className="text-muted" style={{ fontSize: 12 }}>
                        History: {trail.map((t) => `${String(t.step)}: ${String(t.decision)}${t.reason ? ` (${String(t.reason)})` : ""}`).join(" | ")}
                      </div>
                    )}
                    {(r.status === "Returned" || r.status === "Rejected") && (
                      <div className="row" style={{ justifyContent: "flex-end", marginTop: 4 }}>
                        <button type="button" className="btn btn-sm btn-primary" onClick={() => resubmit(String(r.id))}>
                          Resubmit Request
                        </button>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </SectionCard>
  );
}
