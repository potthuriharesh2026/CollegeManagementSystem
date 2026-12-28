"use client";

import React, { useMemo, useState } from "react";
import { Award, CheckCircle2, Clock, Eye, Plus, XCircle } from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { KpiCard, Modal, SectionCard, StatusBadge } from "@/components/ui/Primitives";
import { asArray, EmptyState, FacultyRecord, InlineFeedback, PageHeader, str } from "@/app/(dashboards)/faculty/components/FacultyShared";

export default function StudentCertificates({
  data,
  onUpdated,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  const certs = asArray(data.certificates);
  const certTypes = asArray(data.certificate_types);

  const [statusFilter, setStatusFilter] = useState("All");
  const [open, setOpen] = useState(false);
  const [cType, setCType] = useState(str(certTypes[0]?.type, "Bonafide Certificate"));
  const [purpose, setPurpose] = useState("");
  const [detail, setDetail] = useState<FacultyRecord | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  const filtered = useMemo(() => certs.filter((c) => statusFilter === "All" || str(c.status) === statusFilter), [certs, statusFilter]);

  async function handleRequest(e: React.FormEvent) {
    e.preventDefault();
    if (purpose.trim().length < 3) {
      setErr("Please enter a clear purpose for the certificate request.");
      return;
    }
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>("/api/student/certificates", {
        method: "POST",
        body: JSON.stringify({ type: cType, purpose: purpose.trim() }),
      });
      if (res.ok === false || res.error) setErr(str(res.error, "Request failed."));
      else {
        setOpen(false);
        setPurpose("");
        const msg = `Submitted ${cType} request.`;
        setOk(msg);
        onUpdated(msg);
      }
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Network error");
    } finally {
      setBusy(false);
    }
  }

  async function handleCancel(certId: string) {
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>(`/api/student/certificates/${certId}/cancel`, { method: "POST" });
      if (res.ok === false || res.error) setErr(str(res.error, "Cancellation failed."));
      else {
        setDetail(null);
        setOk(`Cancelled certificate request ${certId}.`);
        onUpdated(`Cancelled ${certId}.`);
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
        title="Certificates & Documents"
        subtitle="Request official academic certificates and track approval and issuance status"
        action={<button type="button" className="btn btn-sm btn-primary" onClick={() => setOpen(true)}><Plus size={13} /> Request New Certificate</button>}
      />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />

      <div className="kpi-grid">
        <KpiCard label="Total Requests" value={certs.length} icon={<Award size={16} />} />
        <KpiCard label="Pending Review" value={certs.filter((c) => str(c.status) === "Pending").length} icon={<Clock size={16} />} />
        <KpiCard label="Issued" value={certs.filter((c) => str(c.status) === "Issued").length} icon={<CheckCircle2 size={16} />} tone="success" />
        <KpiCard label="Rejected / Cancelled" value={certs.filter((c) => ["Rejected", "Cancelled"].includes(str(c.status))).length} icon={<XCircle size={16} />} />
      </div>

      {certTypes.length > 0 && (
        <SectionCard title="Available Certificate Types" subtitle="Select any type to open a pre-filled request">
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(240px, 1fr))", gap: 12 }}>
            {certTypes.map((ct) => (
              <div key={str(ct.type)} className="card" style={{ padding: 14, display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 8 }}>
                <div>
                  <strong style={{ fontSize: 14 }}>{str(ct.type)}</strong>
                  <p className="text-muted" style={{ margin: "4px 0", fontSize: 12 }}>{str(ct.description)}</p>
                  <span className="pill info" style={{ fontSize: 11 }}>{str(ct.eligibility)} · ~{str(ct.processing_days)}d</span>
                </div>
                <button type="button" className="btn btn-sm btn-outline" onClick={() => { setCType(str(ct.type)); setOpen(true); }}>
                  Request
                </button>
              </div>
            ))}
          </div>
        </SectionCard>
      )}

      <SectionCard
        title={`My Certificate Requests (${filtered.length})`}
        action={
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="All">All Statuses</option>
            <option value="Pending">Pending</option>
            <option value="Approved">Approved</option>
            <option value="Issued">Issued</option>
            <option value="Rejected">Rejected</option>
            <option value="Cancelled">Cancelled</option>
          </select>
        }
      >
        {filtered.length === 0 ? <EmptyState title="No certificate requests" description="Submit a certificate request using the button above." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Request ID</th><th>Certificate Type</th><th>Purpose</th><th>Requested</th><th>Status</th><th>Action</th></tr></thead>
              <tbody>
                {filtered.map((c) => (
                  <tr key={str(c.id)}>
                    <td className="tabular">{str(c.id)}</td>
                    <td><strong>{str(c.type)}</strong></td>
                    <td>{str(c.purpose)}</td>
                    <td className="tabular">{str(c.requested_at).slice(0, 10)}</td>
                    <td><StatusBadge value={c.status || "Pending"} /></td>
                    <td><button type="button" className="btn btn-sm" onClick={() => setDetail(c)}><Eye size={12} /> Track</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <Modal open={open} title="Request New Certificate" onClose={() => setOpen(false)}>
        <form onSubmit={handleRequest} className="stack" style={{ gap: 12 }}>
          <div className="field">
            <label htmlFor="cert-type">Certificate Type</label>
            <select id="cert-type" value={cType} onChange={(e) => setCType(e.target.value)}>
              {(certTypes.length ? certTypes.map((ct) => str(ct.type)) : ["Bonafide Certificate", "Conduct Certificate", "Transfer Certificate"]).map((t) => (
                <option key={t} value={t}>{t}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="cert-purpose">Purpose</label>
            <textarea id="cert-purpose" rows={3} value={purpose} onChange={(e) => setPurpose(e.target.value)} required placeholder="e.g., Scholarship renewal, Passport verification, Internship..." />
          </div>
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Submitting..." : "Submit Request"}</button>
          </div>
        </form>
      </Modal>

      <Modal open={Boolean(detail)} title={detail ? `Certificate Request · ${str(detail.id)}` : "Request Details"} onClose={() => setDetail(null)}>
        {detail && (
          <div className="stack" style={{ gap: 12 }}>
            <div className="kv-grid">
              <div><div className="kv-key">Type</div><div className="kv-val">{str(detail.type)}</div></div>
              <div><div className="kv-key">Status</div><div className="kv-val"><StatusBadge value={detail.status || "Pending"} /></div></div>
              <div><div className="kv-key">Issuing Office</div><div className="kv-val">{str(detail.issuing_department, "Principal / HOD Office")}</div></div>
              <div><div className="kv-key">Requested Date</div><div className="kv-val tabular">{str(detail.requested_at).slice(0, 10)}</div></div>
              <div style={{ gridColumn: "1 / -1" }}><div className="kv-key">Purpose</div><div className="kv-val">{str(detail.purpose)}</div></div>
            </div>
            <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
              {str(detail.status) === "Pending" && (
                <button type="button" className="btn btn-sm btn-outline" disabled={busy} onClick={() => handleCancel(str(detail.id))}>
                  Cancel Request
                </button>
              )}
              <button type="button" className="btn btn-sm btn-primary" onClick={() => setDetail(null)}>Close</button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
