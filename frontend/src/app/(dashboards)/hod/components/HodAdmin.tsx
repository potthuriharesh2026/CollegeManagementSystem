"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  Award,
  Bell,
  Building2,
  Bus,
  Calendar,
  CheckCircle2,
  ClipboardList,
  Eye,
  FlaskConical,
  MessageSquare,
  Plus,
  Send,
  XCircle,
} from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { KpiCard, Modal, SectionCard, StatusBadge } from "@/components/ui/Primitives";
import {
  asArray,
  csvDownload,
  EmptyState,
  ExportButtons,
  FacultyRecord,
  InlineFeedback,
  num,
  PageHeader,
  str,
} from "@/app/(dashboards)/faculty/components/FacultyShared";

/* ─── Faculty Leave Management (LIVE: POST /api/hod/faculty-leaves/{id}/decide) ─ */
export function HodFacultyLeavesView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const leaves = asArray(data.faculty_leaves);
  const faculty = asArray(data.faculty);
  const facById = useMemo(() => new Map(faculty.map((f) => [str(f.id), str(f.name)])), [faculty]);

  const [statusFilter, setStatusFilter] = useState("All");
  const [target, setTarget] = useState<FacultyRecord | null>(null);
  const [decision, setDecision] = useState<"Approved" | "Rejected" | "Returned">("Approved");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  const filtered = useMemo(
    () => leaves.filter((l) => statusFilter === "All" || str(l.status) === statusFilter),
    [leaves, statusFilter]
  );

  async function submitDecision(e: React.FormEvent) {
    e.preventDefault();
    if (!target) return;
    if ((decision === "Rejected" || decision === "Returned") && !reason.trim()) {
      setErr(`${decision} requires a written reason.`);
      return;
    }
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>(`/api/hod/faculty-leaves/${str(target.id)}/decide`, {
        method: "POST",
        body: JSON.stringify({ decision, reason: reason.trim() }),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Failed to record leave decision."));
      } else {
        setTarget(null);
        setReason("");
        const msg = `Faculty leave ${str(target.id)} marked ${decision}.`;
        setOk(msg);
        onUpdated(msg);
      }
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Network error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Faculty Leave and Requests"
        subtitle="Review department faculty leave applications and record official decisions (self-approval blocked)"
      />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />

      <div className="kpi-grid">
        <KpiCard label="Total Applications" value={leaves.length} sub="Department faculty leaves" icon={<Calendar size={16} />} />
        <KpiCard label="Pending Review" value={leaves.filter((l) => str(l.status) === "Pending").length} sub="Awaiting HOD decision" icon={<ClipboardList size={16} />} />
        <KpiCard label="Approved" value={leaves.filter((l) => str(l.status) === "Approved").length} sub="Sanctioned" icon={<CheckCircle2 size={16} />} tone="success" />
        <KpiCard label="Rejected / Returned" value={leaves.filter((l) => ["Rejected", "Returned"].includes(str(l.status))).length} sub="With remarks" icon={<XCircle size={16} />} />
      </div>

      <SectionCard
        title={`Leave Applications (${filtered.length})`}
        action={
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="All">All Statuses</option>
            <option value="Pending">Pending</option>
            <option value="Approved">Approved</option>
            <option value="Rejected">Rejected</option>
            <option value="Returned">Returned</option>
          </select>
        }
      >
        {filtered.length === 0 ? (
          <EmptyState title="No leave applications" description="No faculty leave requests match the selected status." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Faculty</th><th>Dates</th><th>Reason</th><th>Status</th><th>Action</th></tr></thead>
              <tbody>
                {filtered.map((l) => (
                  <tr key={str(l.id)}>
                    <td className="tabular">{str(l.id)}</td>
                    <td><strong>{facById.get(str(l.user_id)) || str(l.user_id)}</strong></td>
                    <td className="tabular">{str(l.from_date)} → {str(l.to_date)}</td>
                    <td>
                      {str(l.reason)}
                      {l.reason_note ? <div className="text-muted" style={{ fontSize: 12 }}>HOD Note: {str(l.reason_note)}</div> : null}
                    </td>
                    <td><StatusBadge value={l.status || "Pending"} /></td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-sm btn-primary"
                        onClick={() => {
                          setTarget(l);
                          setDecision("Approved");
                          setReason("");
                          setErr("");
                        }}
                      >
                        Review
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <Modal open={Boolean(target)} title={target ? `Review Faculty Leave · ${str(target.id)}` : "Review Leave"} onClose={() => setTarget(null)}>
        {target && (
          <form onSubmit={submitDecision} className="stack" style={{ gap: 12 }}>
            <div className="kv-grid" style={{ padding: 10, background: "var(--color-surface-subtle)", borderRadius: 8 }}>
              <div><div className="kv-key">Faculty</div><div className="kv-val">{facById.get(str(target.user_id)) || str(target.user_id)}</div></div>
              <div><div className="kv-key">Duration</div><div className="kv-val tabular">{str(target.from_date)} → {str(target.to_date)}</div></div>
              <div style={{ gridColumn: "1 / -1" }}><div className="kv-key">Reason</div><div className="kv-val">{str(target.reason)}</div></div>
            </div>
            <div className="field">
              <label htmlFor="hl-dec">Decision</label>
              <select id="hl-dec" value={decision} onChange={(e) => setDecision(e.target.value as typeof decision)}>
                <option value="Approved">Approve</option>
                <option value="Returned">Return for Clarification</option>
                <option value="Rejected">Reject</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="hl-reason">Remarks {(decision === "Rejected" || decision === "Returned") ? "(Required)" : "(Optional)"}</label>
              <textarea
                id="hl-reason"
                rows={3}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                required={decision === "Rejected" || decision === "Returned"}
                placeholder="Provide clear decision remarks..."
              />
            </div>
            <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
              <button type="button" className="btn" onClick={() => setTarget(null)}>Cancel</button>
              <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving..." : `Submit ${decision}`}</button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}

/* ─── NAAC Evidence Review (LIVE: POST /api/hod/naac/{id}/decide) ───────── */
export function HodNaacView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const evidence = asArray(data.naac_evidence);
  const [target, setTarget] = useState<FacultyRecord | null>(null);
  const [decision, setDecision] = useState<"Verified" | "Approved" | "Returned" | "Rejected">("Verified");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  async function submitDecision(e: React.FormEvent) {
    e.preventDefault();
    if (!target) return;
    if ((decision === "Rejected" || decision === "Returned") && !reason.trim()) {
      setErr(`${decision} requires a written reason.`);
      return;
    }
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>(`/api/hod/naac/${str(target.id)}/decide`, {
        method: "POST",
        body: JSON.stringify({ decision, reason: reason.trim() }),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Failed to update NAAC evidence."));
      } else {
        setTarget(null);
        setReason("");
        const msg = `NAAC evidence ${str(target.id)} marked ${decision} (notifies Faculty & NAAC Cell).`;
        setOk(msg);
        onUpdated(msg);
      }
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Network error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="NAAC Data and Evidence"
        subtitle="Verify faculty-submitted accreditation evidence before forwarding to the NAAC Cell"
      />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />

      <div className="kpi-grid">
        <KpiCard label="Total Submissions" value={evidence.length} sub="Department evidence" icon={<Award size={16} />} />
        <KpiCard label="Pending HOD Review" value={evidence.filter((e) => str(e.hod_status) === "Pending").length} sub="Action required" icon={<ClipboardList size={16} />} />
        <KpiCard label="Verified / Approved" value={evidence.filter((e) => ["Verified", "Approved"].includes(str(e.hod_status))).length} sub="Forwarded to NAAC" icon={<CheckCircle2 size={16} />} tone="success" />
      </div>

      <SectionCard title={`Evidence Queue (${evidence.length})`}>
        {evidence.length === 0 ? (
          <EmptyState title="No NAAC evidence submitted" description="Faculty submissions will appear here for department verification." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Cycle</th><th>Criterion</th><th>Title</th><th>Submitted By</th><th>HOD Status</th><th>Action</th></tr></thead>
              <tbody>
                {evidence.map((ev) => (
                  <tr key={str(ev.id)}>
                    <td className="tabular">{str(ev.id)}</td>
                    <td className="tabular">{str(ev.cycle_id)}</td>
                    <td><span className="pill info">{str(ev.criterion)}</span></td>
                    <td>
                      <strong>{str(ev.title)}</strong>
                      {ev.reason_note ? <div className="text-muted" style={{ fontSize: 12 }}>Note: {str(ev.reason_note)}</div> : null}
                    </td>
                    <td className="tabular">{str(ev.submitted_by)}</td>
                    <td><StatusBadge value={ev.hod_status || "Pending"} /></td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-sm btn-primary"
                        onClick={() => {
                          setTarget(ev);
                          setDecision("Verified");
                          setReason("");
                          setErr("");
                        }}
                      >
                        Review
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <Modal open={Boolean(target)} title={target ? `Verify NAAC Evidence · ${str(target.id)}` : "Verify Evidence"} onClose={() => setTarget(null)}>
        {target && (
          <form onSubmit={submitDecision} className="stack" style={{ gap: 12 }}>
            <div className="kv-grid" style={{ padding: 10, background: "var(--color-surface-subtle)", borderRadius: 8 }}>
              <div><div className="kv-key">Criterion</div><div className="kv-val">{str(target.criterion)} ({str(target.cycle_id)})</div></div>
              <div><div className="kv-key">Submitted By</div><div className="kv-val">{str(target.submitted_by)}</div></div>
              <div style={{ gridColumn: "1 / -1" }}><div className="kv-key">Evidence Title</div><div className="kv-val">{str(target.title)}</div></div>
            </div>
            <div className="field">
              <label htmlFor="hn-dec">Review Decision</label>
              <select id="hn-dec" value={decision} onChange={(e) => setDecision(e.target.value as typeof decision)}>
                <option value="Verified">Verify & Forward to NAAC</option>
                <option value="Approved">Approve</option>
                <option value="Returned">Return for Correction</option>
                <option value="Rejected">Reject</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="hn-reason">Comments {(decision === "Rejected" || decision === "Returned") ? "(Required)" : "(Optional)"}</label>
              <textarea
                id="hn-reason"
                rows={3}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                required={decision === "Rejected" || decision === "Returned"}
                placeholder="Document completeness remarks..."
              />
            </div>
            <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
              <button type="button" className="btn" onClick={() => setTarget(null)}>Cancel</button>
              <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving..." : `Save ${decision}`}</button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}

/* ─── Department Announcements & Events (LIVE: POST /api/hod/announcements) ─ */
export function HodAnnouncementsView({
  data,
  onUpdated,
  isEvents,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
  isEvents?: boolean;
}) {
  const announcements = asArray(data.announcements);
  const [title, setTitle] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  async function publish(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim() || !message.trim()) {
      setErr("Title and message are required.");
      return;
    }
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>("/api/hod/announcements", {
        method: "POST",
        body: JSON.stringify({ title: title.trim(), message: message.trim() }),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Failed to publish notification."));
      } else {
        setTitle("");
        setMessage("");
        setOk("Notification published successfully.");
        onUpdated("Department notification published.");
      }
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Network error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title={isEvents ? "Department Events" : "Department Notifications"}
        subtitle="Publish official department announcements and review recent alerts"
      />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />

      <div className="grid-2" style={{ alignItems: "start" }}>
        <SectionCard title="Publish Department Announcement" subtitle="Sent via POST /api/hod/announcements">
          <form onSubmit={publish} className="stack" style={{ gap: 12 }}>
            <div className="field">
              <label htmlFor="ha-title">Title</label>
              <input id="ha-title" value={title} onChange={(e) => setTitle(e.target.value)} required placeholder="e.g., Department Project Review Schedule" />
            </div>
            <div className="field">
              <label htmlFor="ha-msg">Message</label>
              <textarea id="ha-msg" rows={4} value={message} onChange={(e) => setMessage(e.target.value)} required placeholder="Details, dates, and instructions..." />
            </div>
            <button type="submit" className="btn btn-primary" disabled={busy}>
              <Send size={13} /> {busy ? "Publishing..." : "Publish Announcement"}
            </button>
          </form>
        </SectionCard>

        <SectionCard title={`Recent Notifications (${announcements.length})`}>
          {announcements.length === 0 ? (
            <EmptyState title="No notifications yet" description="Published announcements will appear here." />
          ) : (
            <div className="stack" style={{ gap: 8 }}>
              {announcements.map((a, i) => (
                <div key={str(a.id, String(i))} className="list-item" style={{ alignItems: "flex-start" }}>
                  <div>
                    <div className="row" style={{ gap: 6 }}>
                      <Bell size={13} />
                      <strong>{str(a.title)}</strong>
                    </div>
                    <p className="text-muted" style={{ margin: "4px 0 0", fontSize: 12.5 }}>{str(a.message)}</p>
                  </div>
                  <span className="text-muted tabular" style={{ fontSize: 11.5 }}>{str(a.created_at).slice(0, 10)}</span>
                </div>
              ))}
            </div>
          )}
        </SectionCard>
      </div>
    </div>
  );
}

/* ─── Department Resources: Transport & Hostel Oversight + Budgets (LIVE GET) ─ */
export function HodResourcesView({ data }: { data: FacultyRecord }) {
  const budgets = asArray(data.budget_requests);
  const [transport, setTransport] = useState<{ routes: FacultyRecord[]; allocations: FacultyRecord[] }>({ routes: [], allocations: asArray(data.transport_overview) });
  const [hostel, setHostel] = useState<{ blocks: FacultyRecord[]; allocations: FacultyRecord[] }>({ blocks: [], allocations: asArray(data.hostel_overview) });

  useEffect(() => {
    let active = true;
    Promise.all([
      boltFetch<{ routes?: FacultyRecord[]; allocations?: FacultyRecord[] }>("/api/hod/transport").catch(() => null),
      boltFetch<{ blocks?: FacultyRecord[]; allocations?: FacultyRecord[] }>("/api/hod/hostel").catch(() => null),
    ]).then(([tRes, hRes]) => {
      if (!active) return;
      if (tRes) setTransport({ routes: asArray(tRes.routes), allocations: asArray(tRes.allocations) });
      if (hRes) setHostel({ blocks: asArray(hRes.blocks), allocations: asArray(hRes.allocations) });
    });
    return () => { active = false; };
  }, []);

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Department Resources"
        subtitle="Departmental transport, hostel student welfare oversight, and budget requests (read-only)"
        readOnly
      />
      <div className="kpi-grid">
        <KpiCard label="Transport Routes" value={transport.routes.length} sub={`${transport.allocations.length} allocation(s)`} icon={<Bus size={16} />} />
        <KpiCard label="Hostel Blocks" value={hostel.blocks.length} sub={`${hostel.allocations.length} allocation(s)`} icon={<Building2 size={16} />} />
        <KpiCard label="Budget Requests" value={budgets.length} sub="Department requests" icon={<ClipboardList size={16} />} />
      </div>

      <div className="grid-2" style={{ alignItems: "start" }}>
        <SectionCard title="Transport Oversight" subtitle="Managed by Transport In-charge (read-only)">
          {transport.allocations.length === 0 ? <EmptyState title="No transport allocations" description="No students allocated to campus routes." /> : (
            <div className="table-wrap">
              <table>
                <thead><tr><th>Student</th><th>Route</th><th>Stop</th><th>Fee Status</th></tr></thead>
                <tbody>
                  {transport.allocations.map((a) => (
                    <tr key={str(a.id)}>
                      <td className="tabular">{str(a.student_id)}</td>
                      <td>{str(a.route_id)}</td>
                      <td>{str(a.stop)}</td>
                      <td><StatusBadge value={a.fee_status || "Pending"} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </SectionCard>

        <SectionCard title="Hostel Oversight" subtitle="Managed by Hostel Warden (read-only)">
          {hostel.allocations.length === 0 ? <EmptyState title="No hostel allocations" description="No students currently allotted hostel rooms." /> : (
            <div className="table-wrap">
              <table>
                <thead><tr><th>Student</th><th>Block</th><th>Room</th><th>Fee Status</th></tr></thead>
                <tbody>
                  {hostel.allocations.map((a) => (
                    <tr key={str(a.id)}>
                      <td className="tabular">{str(a.student_id)}</td>
                      <td>{str(a.block_id)}</td>
                      <td>{str(a.room_no || a.room)}</td>
                      <td><StatusBadge value={a.fee_status || "Pending"} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </SectionCard>
      </div>

      <SectionCard title={`Department Budget Requests (${budgets.length})`} subtitle="Financial approvals coordinated with Accounts & Principal">
        {budgets.length === 0 ? <EmptyState title="No budget requests" description="No department budget requests found." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Title</th><th>Amount</th><th>Status</th></tr></thead>
              <tbody>
                {budgets.map((b) => (
                  <tr key={str(b.id)}>
                    <td className="tabular">{str(b.id)}</td>
                    <td>{str(b.title || b.purpose)}</td>
                    <td className="tabular">₹{num(b.amount).toLocaleString("en-IN")}</td>
                    <td><StatusBadge value={b.status || "Pending"} /></td>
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

/* ─── Laboratories & Inventory ──────────────────────────────────────────── */
export function HodLabsView({ data, isInventory }: { data: FacultyRecord; isInventory?: boolean }) {
  const subjects = asArray(data.subjects).filter((s) => str(s.type).toLowerCase().includes("lab") || str(s.type).toLowerCase().includes("pract"));
  const budgets = asArray(data.budget_requests);
  const [labs, setLabs] = useState<FacultyRecord[]>([]);
  const [inv, setInv] = useState<{ items: FacultyRecord[]; assets: FacultyRecord[]; purchase_orders: FacultyRecord[] }>({ items: [], assets: [], purchase_orders: [] });

  useEffect(() => {
    let active = true;
    if (isInventory) {
      boltFetch<{ items?: FacultyRecord[]; assets?: FacultyRecord[]; purchase_orders?: FacultyRecord[] }>("/api/hod/inventory")
        .then((res) => {
          if (active && res) setInv({ items: asArray(res.items), assets: asArray(res.assets), purchase_orders: asArray(res.purchase_orders) });
        })
        .catch(() => {});
    } else {
      boltFetch<{ laboratories?: FacultyRecord[] }>("/api/hod/laboratories")
        .then((res) => {
          if (active && res && Array.isArray(res.laboratories)) setLabs(res.laboratories);
        })
        .catch(() => {});
    }
    return () => { active = false; };
  }, [isInventory]);

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title={isInventory ? "Department Inventory" : "Laboratories"}
        subtitle={isInventory ? "Equipment, lab stock, purchase orders & procurement oversight" : "Department laboratory rooms, capacities, and practical subjects"}
        readOnly
      />
      {isInventory ? (
        <div className="stack" style={{ gap: 16 }}>
          <SectionCard title={`Lab Equipment & Inventory Stock (${inv.items.length})`}>
            {inv.items.length === 0 ? <EmptyState title="No inventory items" description="Department inventory items will appear here." /> : (
              <div className="table-wrap">
                <table>
                  <thead><tr><th>SKU</th><th>Item</th><th>Lab</th><th>On Hand</th><th>Reorder Level</th><th>Status</th></tr></thead>
                  <tbody>
                    {inv.items.map((it) => (
                      <tr key={str(it.id)}>
                        <td className="tabular">{str(it.sku)}</td>
                        <td><strong>{str(it.name)}</strong></td>
                        <td>{str(it.lab_name)}</td>
                        <td className="tabular">{num(it.quantity_on_hand)}</td>
                        <td className="tabular">{num(it.reorder_level)}</td>
                        <td><StatusBadge value={it.status || "Available"} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </SectionCard>
          <SectionCard title={`Fixed Assets (${inv.assets.length}) · Purchase Orders (${inv.purchase_orders.length})`}>
            {inv.assets.length === 0 && inv.purchase_orders.length === 0 ? <EmptyState title="No assets or POs" description="Registered assets and purchase orders will appear here." /> : (
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Tag / PO</th><th>Name / Category</th><th>Value</th><th>Status</th></tr></thead>
                  <tbody>
                    {inv.assets.map((a) => (
                      <tr key={str(a.id)}>
                        <td className="tabular">{str(a.asset_tag)}</td>
                        <td><strong>{str(a.name)}</strong> ({str(a.category)})</td>
                        <td className="tabular">₹{num(a.purchase_cost).toLocaleString("en-IN")}</td>
                        <td><StatusBadge value={a.status || "Active"} /></td>
                      </tr>
                    ))}
                    {inv.purchase_orders.map((po) => (
                      <tr key={str(po.id)}>
                        <td className="tabular">{str(po.po_number)}</td>
                        <td>Purchase Order</td>
                        <td className="tabular">₹{num(po.total_amount).toLocaleString("en-IN")}</td>
                        <td><StatusBadge value={po.status || "Draft"} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </SectionCard>
          <SectionCard title={`Procurement & Budget Requests (${budgets.length})`}>
            {budgets.length === 0 ? <EmptyState title="No procurement requests" description="No department budget items found." /> : (
              <div className="table-wrap">
                <table>
                  <thead><tr><th>ID</th><th>Purpose</th><th>Amount</th><th>Status</th></tr></thead>
                  <tbody>
                    {budgets.map((b) => (
                      <tr key={str(b.id)}>
                        <td className="tabular">{str(b.id)}</td>
                        <td>{str(b.title || b.purpose)}</td>
                        <td className="tabular">₹{num(b.amount).toLocaleString("en-IN")}</td>
                        <td><StatusBadge value={b.status || "Pending"} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </SectionCard>
        </div>
      ) : (
        <div className="stack" style={{ gap: 16 }}>
          <SectionCard title={`Dedicated Laboratories (${labs.length})`}>
            {labs.length === 0 ? <EmptyState title="No dedicated labs registered" description="Department labs registered in Campus Ops will appear here." /> : (
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Code</th><th>Laboratory Name</th><th>Capacity</th><th>Status</th></tr></thead>
                  <tbody>
                    {labs.map((lb) => (
                      <tr key={str(lb.id)}>
                        <td className="tabular"><strong>{str(lb.code)}</strong></td>
                        <td><span className="row" style={{ gap: 6 }}><FlaskConical size={13} /> {str(lb.name)}</span></td>
                        <td className="tabular">{num(lb.capacity)} seats</td>
                        <td><StatusBadge value={lb.is_active ? "Active" : "Inactive"} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </SectionCard>
          <SectionCard title={`Laboratory Subjects (${subjects.length})`}>
            {subjects.length === 0 ? <EmptyState title="No lab subjects found" description="No Laboratory subjects mapped to this department." /> : (
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Code</th><th>Laboratory</th><th>Semester</th><th>Credits</th><th>Faculty</th></tr></thead>
                  <tbody>
                    {subjects.map((s) => (
                      <tr key={str(s.code)}>
                        <td className="tabular"><strong>{str(s.code)}</strong></td>
                        <td><span className="row" style={{ gap: 6 }}><FlaskConical size={13} /> {str(s.name)}</span></td>
                        <td className="tabular">Sem {str(s.semester)}</td>
                        <td className="tabular">{str(s.credits, "0")}</td>
                        <td>{str(s.faculty_id)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </SectionCard>
        </div>
      )}
    </div>
  );
}

/* ─── Student Requests (LIVE: POST /api/hod/student-requests/{id}/decide) ─ */
export function HodStudentRequestsView({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated?: (msg: string) => void;
}) {
  const requests = asArray(data.student_requests);
  const [selected, setSelected] = useState<FacultyRecord | null>(null);
  const [decision, setDecision] = useState("Resolved");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");

  async function submitDecision(e: React.FormEvent) {
    e.preventDefault();
    if (!selected) return;
    const id = str(selected.id);
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>(`/api/hod/student-requests/${encodeURIComponent(id)}/decide`, {
        method: "POST",
        body: JSON.stringify({ decision, remarks: note.trim() }),
      });
      if (res.ok === false || res.error) {
        setErr(str(res.error, "Failed to update student request."));
      } else {
        setSelected(null);
        setNotice(`Request ${id.slice(0, 8)} marked ${str(res.status, decision)}.`);
        onUpdated?.(`Student request marked ${str(res.status, decision)}.`);
      }
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Network error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Student Requests" subtitle="Department student requests and escalations" />
      <InlineFeedback error={err} success={notice} onClearError={() => setErr("")} onClearSuccess={() => setNotice("")} />
      <SectionCard title={`Requests (${requests.length})`}>
        {requests.length === 0 ? <EmptyState title="No student requests" description="No open department student requests." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Student</th><th>Category</th><th>Description</th><th>Status</th><th>Action</th></tr></thead>
              <tbody>
                {requests.map((r) => (
                  <tr key={str(r.id)}>
                    <td className="tabular">{str(r.id).slice(0, 8)}</td>
                    <td className="tabular">{str(r.student_id)}</td>
                    <td><span className="pill info">{str(r.category)}</span></td>
                    <td>{str(r.description)}</td>
                    <td><StatusBadge value={r.status || "Open"} /></td>
                    <td><button type="button" className="btn btn-sm" onClick={() => { setSelected(r); setNote(str(r.response, "")); setDecision("Resolved"); }}><MessageSquare size={12} /> Review</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>
      <Modal open={Boolean(selected)} title={selected ? `Request ${str(selected.id).slice(0, 8)}` : "Request"} onClose={() => setSelected(null)}>
        {selected && (
          <form onSubmit={submitDecision} className="stack" style={{ gap: 12 }}>
            <div className="text-muted" style={{ fontSize: 13 }}>{str(selected.description)}</div>
            <div className="field">
              <label htmlFor="hsr-dec">Decision</label>
              <select id="hsr-dec" value={decision} onChange={(e) => setDecision(e.target.value)}>
                <option value="Resolved">Resolve Request</option>
                <option value="Investigating">Mark Under Review</option>
                <option value="Closed">Close / Reject</option>
              </select>
            </div>
            <div className="field"><label htmlFor="hsr-note">HOD Remarks</label><textarea id="hsr-note" rows={3} value={note} onChange={(e) => setNote(e.target.value)} required /></div>
            <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
              <button type="button" className="btn" onClick={() => setSelected(null)}>Cancel</button>
              <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving..." : "Submit Decision"}</button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}

/* ─── Department Reports ────────────────────────────────────────────────── */
export function HodReportsView({ data }: { data: FacultyRecord }) {
  const attendance = asArray(data.attendance);
  const faculty = asArray(data.faculty);
  const subjects = asArray(data.subjects);
  const marks = asArray(data.internal_marks);
  const naac = asArray(data.naac_evidence);
  const [kind, setKind] = useState<"attendance" | "marks" | "naac">("attendance");

  function doExport() {
    if (kind === "attendance") {
      csvDownload("hod_attendance_summary.csv", ["Student", "Subject", "Attended", "Conducted", "Pct"], attendance.map((a) => [str(a.student_id), str(a.subject_code), num(a.attended), num(a.conducted), num(a.percentage)]));
    } else if (kind === "marks") {
      csvDownload("hod_marks_summary.csv", ["Student", "Subject", "Exam", "Marks", "Max"], marks.map((m) => [str(m.student_id), str(m.subject_code), str(m.exam), num(m.marks), num(m.max_marks, 30)]));
    } else {
      csvDownload("hod_naac_summary.csv", ["ID", "Criterion", "Title", "HOD Status"], naac.map((e) => [str(e.id), str(e.criterion), str(e.title), str(e.hod_status)]));
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Department Reports" subtitle="Consolidated department exports for Principal & accreditation review" action={<ExportButtons onCsv={doExport} onPrint={() => window.print()} />} />
      <div className="kpi-grid">
        <KpiCard label="Faculty" value={faculty.length} sub="Department strength" />
        <KpiCard label="Subjects" value={subjects.length} sub="Active curriculum" />
        <KpiCard label="Marks Entries" value={marks.length} sub="Internal assessments" />
        <KpiCard label="NAAC Items" value={naac.length} sub="Evidence submissions" />
      </div>
      <div className="row" style={{ gap: 8 }}>
        <button type="button" className={`btn btn-sm ${kind === "attendance" ? "btn-primary" : "btn-outline"}`} onClick={() => setKind("attendance")}>Attendance</button>
        <button type="button" className={`btn btn-sm ${kind === "marks" ? "btn-primary" : "btn-outline"}`} onClick={() => setKind("marks")}>Internal Marks</button>
        <button type="button" className={`btn btn-sm ${kind === "naac" ? "btn-primary" : "btn-outline"}`} onClick={() => setKind("naac")}>NAAC Evidence</button>
      </div>
      <SectionCard title={`Preview (${kind.toUpperCase()})`} subtitle="Use Export CSV or Print / PDF above to download">
        <p className="text-muted" style={{ margin: 0, fontSize: 13 }}>
          Ready to export <strong>{kind === "attendance" ? attendance.length : kind === "marks" ? marks.length : naac.length}</strong> live record(s) from the department dashboard.
        </p>
      </SectionCard>
    </div>
  );
}
