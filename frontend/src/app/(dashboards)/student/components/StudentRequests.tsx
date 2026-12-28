"use client";

import React, { useMemo, useState } from "react";
import { CheckCircle2, MessageSquare, Plus, Search, Send } from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { KpiCard, Modal, SectionCard, StatusBadge } from "@/components/ui/Primitives";
import { asArray, EmptyState, FacultyRecord, InlineFeedback, PageHeader, str } from "@/app/(dashboards)/faculty/components/FacultyShared";

export default function StudentRequests({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const requests = asArray(data.requests);
  const categories = (Array.isArray(data.categories) ? data.categories : ["Academic", "Examination", "Fees", "Transport", "Hostel", "Library", "General"]) as string[];

  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("All");
  const [open, setOpen] = useState(false);
  const [category, setCategory] = useState(categories[0] || "Academic");
  const [description, setDescription] = useState("");
  const [detail, setDetail] = useState<FacultyRecord | null>(null);
  const [reply, setReply] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return requests.filter((r) => {
      if (statusFilter !== "All" && str(r.status) !== statusFilter) return false;
      if (!q) return true;
      return [r.id, r.category, r.description, r.assigned_department].some((v) => str(v, "").toLowerCase().includes(q));
    });
  }, [requests, query, statusFilter]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (description.trim().length < 5) {
      setErr("Description must be at least 5 characters.");
      return;
    }
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>("/api/student/requests", {
        method: "POST",
        body: JSON.stringify({ category, description: description.trim() }),
      });
      if (res.ok === false || res.error) setErr(str(res.error, "Failed to submit request."));
      else {
        setOpen(false);
        setDescription("");
        const id = str((res.request as FacultyRecord | undefined)?.id, "");
        const msg = `Support ticket ${id} submitted and routed automatically.`;
        setOk(msg);
        onUpdated(msg);
      }
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Network error");
    } finally {
      setBusy(false);
    }
  }

  async function handleReply(e: React.FormEvent) {
    e.preventDefault();
    if (!detail || !reply.trim()) return;
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>(`/api/student/requests/${str(detail.id)}/reply`, {
        method: "POST",
        body: JSON.stringify({ message: reply.trim() }),
      });
      if (res.ok === false || res.error) setErr(str(res.error, "Failed to send reply."));
      else {
        setReply("");
        if (res.request) setDetail(res.request as FacultyRecord);
        setOk("Reply added to ticket.");
        onUpdated("Reply sent.");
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
        title="Requests & Support"
        subtitle="Submit academic, examination, fee, campus, or technical tickets routed to the responsible department"
        action={<button type="button" className="btn btn-sm btn-primary" onClick={() => setOpen(true)}><Plus size={13} /> Create New Request</button>}
      />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />

      <div className="kpi-grid">
        <KpiCard label="Total Tickets" value={requests.length} icon={<MessageSquare size={16} />} />
        <KpiCard label="Open / Active" value={requests.filter((r) => ["Open", "In Progress"].includes(str(r.status))).length} />
        <KpiCard label="Resolved" value={requests.filter((r) => ["Resolved", "Closed"].includes(str(r.status))).length} icon={<CheckCircle2 size={16} />} tone="success" />
      </div>

      <SectionCard
        title={`My Tickets (${filtered.length})`}
        action={
          <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
            <div className="cms-search-box" style={{ display: "flex", width: 220 }}>
              <Search size={14} />
              <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search ID, category, text..." />
            </div>
            <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="All">All Statuses</option>
              <option value="Open">Open</option>
              <option value="In Progress">In Progress</option>
              <option value="Resolved">Resolved</option>
            </select>
          </div>
        }
      >
        {filtered.length === 0 ? <EmptyState title="No tickets found" description="Create a request or adjust your search filter." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Ticket ID</th><th>Category</th><th>Assigned Dept</th><th>Description</th><th>Status</th><th>Action</th></tr></thead>
              <tbody>
                {filtered.map((r) => (
                  <tr key={str(r.id)}>
                    <td className="tabular">{str(r.id)}</td>
                    <td><span className="pill info">{str(r.category)}</span></td>
                    <td>{str(r.assigned_department, "Student Support")}</td>
                    <td style={{ maxWidth: 300 }}>{str(r.description)}</td>
                    <td><StatusBadge value={r.status || "Open"} /></td>
                    <td><button type="button" className="btn btn-sm" onClick={() => { setDetail(r); setReply(""); }}><MessageSquare size={12} /> Open</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <Modal open={open} title="Create Support Ticket" onClose={() => setOpen(false)}>
        <form onSubmit={handleCreate} className="stack" style={{ gap: 12 }}>
          <div className="field">
            <label htmlFor="rq-cat">Category (auto-routed to responsible department)</label>
            <select id="rq-cat" value={category} onChange={(e) => setCategory(e.target.value)}>
              {categories.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
          <div className="field">
            <label htmlFor="rq-desc">Description</label>
            <textarea id="rq-desc" rows={4} value={description} onChange={(e) => setDescription(e.target.value)} required placeholder="Describe your issue or request clearly..." />
          </div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Submitting..." : "Submit Ticket"}</button>
          </div>
        </form>
      </Modal>

      <Modal open={Boolean(detail)} title={detail ? `Ticket ${str(detail.id)} · ${str(detail.category)}` : "Ticket"} onClose={() => setDetail(null)}>
        {detail && (
          <div className="stack" style={{ gap: 12 }}>
            <div className="kv-grid">
              <div><div className="kv-key">Assigned Department</div><div className="kv-val">{str(detail.assigned_department)}</div></div>
              <div><div className="kv-key">Status</div><div className="kv-val"><StatusBadge value={detail.status || "Open"} /></div></div>
            </div>
            <div className="stack" style={{ gap: 6, maxHeight: 220, overflowY: "auto" }}>
              {(asArray(detail.messages).length > 0 ? asArray(detail.messages) : [{ sender: "Student", text: detail.description, created_at: detail.created_at }]).map((m, i) => (
                <div key={i} className="list-item" style={{ flexDirection: "column", alignItems: "flex-start", gap: 2 }}>
                  <div className="row" style={{ width: "100%", justifyContent: "space-between", fontSize: 12 }}>
                    <strong>{str(m.sender, "User")}</strong>
                    <span className="text-muted tabular">{str(m.created_at).slice(0, 16).replace("T", " ")}</span>
                  </div>
                  <div style={{ fontSize: 13 }}>{str(m.text)}</div>
                </div>
              ))}
            </div>
            <form onSubmit={handleReply} className="stack" style={{ gap: 8 }}>
              <textarea rows={2} value={reply} onChange={(e) => setReply(e.target.value)} placeholder="Write a follow-up reply..." required />
              <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
                <button type="button" className="btn btn-sm" onClick={() => setDetail(null)}>Close</button>
                <button type="submit" className="btn btn-sm btn-primary" disabled={busy}><Send size={12} /> Send Reply</button>
              </div>
            </form>
          </div>
        )}
      </Modal>
    </div>
  );
}
