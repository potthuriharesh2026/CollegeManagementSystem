"use client";

import React, { useState } from "react";
import { Award, Bell, CheckCircle2, ClipboardList, FileText } from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { DonutChart, KpiCard, ProgressBarRow, SectionCard, StatusBadge, WelcomeBanner } from "@/components/ui/Primitives";

interface Props {
  data: Record<string, unknown>;
  notifs: Record<string, unknown>[];
  navigate: (moduleName: string) => void;
  openProfile: () => void;
  openNotifs: () => void;
  refresh: () => void;
}

export default function NaacOverview({ data, notifs, navigate, openProfile, openNotifs, refresh }: Props) {
  const [msg, setMsg] = useState("");
  const profile = (data.profile || {}) as Record<string, unknown>;
  const inst = (data.institution || {}) as Record<string, unknown>;
  const kpis = (data.kpis || {}) as Record<string, unknown>;
  const cycles = (Array.isArray(data.cycles) ? data.cycles : []) as Record<string, unknown>[];
  const criteria = (Array.isArray(data.criteria_readiness) ? data.criteria_readiness : []) as Record<string, unknown>[];
  const evidence = (Array.isArray(data.evidence) ? data.evidence : []) as Record<string, unknown>[];
  const instData = (data.institutional_data || {}) as Record<string, unknown>;

  const readiness = Number(kpis.overall_readiness_pct ?? 0);
  const hodDone = evidence.length ? ((evidence.length - Number(kpis.hod_pending ?? 0)) / evidence.length) * 100 : 100;

  async function verify(evId: string, status: string) {
    let reason = "";
    if (status === "Rejected" || status === "Returned") {
      reason = (window.prompt(`Enter written reason to ${status}:`) || "").trim();
      if (!reason) { setMsg(`${status} requires a written reason.`); return; }
    }
    try {
      await boltFetch(`/api/naac/evidence/${evId}/verify`, { method: "POST", body: JSON.stringify({ status, reason }) });
      setMsg(`Evidence ${evId} marked ${status} (HOD, faculty & principal notified).`);
      refresh();
    } catch (e) { setMsg(e instanceof Error ? e.message : "Action failed"); }
  }

  return (
    <div className="stack" style={{ gap: 18 }}>
      {msg && <div className="alert alert-info">{msg}</div>}

      <WelcomeBanner
        title={`Welcome back, ${String(profile.name || "NAAC Coordinator")}`}
        subtitle={`${String(cycles[0]?.name || "Accreditation Cycle")} · Framework: ${String(cycles[0]?.framework || "Configurable")} · AY ${String(inst.academic_year || "2026-27")}`}
        status={String(cycles[0]?.status || "In Progress")}
        action={<button type="button" className="btn btn-primary btn-sm" onClick={openProfile}>View Profile</button>}
      />

      <section className="kpi-grid">
        <KpiCard label="Evidence Readiness" value={`${readiness}%`} sub="Based on verified evidence" icon={<Award size={16} />} onClick={() => navigate("Criteria Management")} />
        <KpiCard label="Evidence Documents" value={String(kpis.total_evidence ?? 0)} sub="Submitted records" icon={<FileText size={16} />} onClick={() => navigate("Evidence Management")} />
        <KpiCard label="Verified Documents" value={String(kpis.verified_evidence ?? 0)} sub="Accepted items" icon={<CheckCircle2 size={16} />} tone="success" onClick={() => navigate("Evidence Management")} />
        <KpiCard label="Pending Review" value={String(kpis.pending_verification ?? 0)} sub="Awaiting NAAC verification" icon={<ClipboardList size={16} />} badge={<StatusBadge value={Number(kpis.pending_verification ?? 0) > 0 ? "Pending" : "Completed"} />} onClick={() => navigate("Department-wise Evidence")} />
        <KpiCard label="Active Cycles" value={String(kpis.active_cycles ?? 0)} sub="Configured frameworks" icon={<Award size={16} />} onClick={() => navigate("Accreditation Cycle Configuration")} />
      </section>

      <SectionCard title="Accreditation Readiness & Criteria Progress" action={<span className="badge">Live Verified Data</span>}>
        <div className="grid-2" style={{ marginBottom: 18 }}>
          <DonutChart percent={readiness} color="var(--color-primary)" label="Overall Verified" sub={`${String(kpis.verified_evidence ?? 0)}/${String(kpis.total_evidence ?? 0)} evidence`} />
          <DonutChart percent={hodDone} color="var(--color-success)" label="HOD Pre-Check" sub={`${Number(kpis.total_evidence ?? 0) - Number(kpis.hod_pending ?? 0)}/${String(kpis.total_evidence ?? 0)} checked`} />
        </div>
        <div className="stack" style={{ paddingTop: 14, borderTop: "1px solid var(--color-border)" }}>
          {criteria.map((c, i) => {
            const pct = Number(c.readiness_pct ?? 0);
            return (
              <ProgressBarRow
                key={i}
                label={`${String(c.criterion)} — ${String(c.area)}`}
                valueLabel={`${String(c.verified)}/${String(c.submitted)} verified (${pct}%)`}
                percent={pct}
                color={pct >= 70 ? "var(--color-success)" : "var(--color-accent)"}
              />
            );
          })}
        </div>
      </SectionCard>

      <SectionCard title={`Evidence & Verification Queue (${evidence.length})`} action={<button type="button" className="btn btn-sm" onClick={() => navigate("Evidence Management")}>Open Repository</button>}>
        <div className="stack">
          {evidence.map((e) => (
            <div key={String(e.id)} className="list-item" style={{ flexWrap: "wrap" }}>
              <div><div style={{ fontWeight: 600 }}>{String(e.title)}</div><div className="text-muted" style={{ fontSize: 12.5 }}>{String(e.criterion)} · By {String(e.submitted_by)} · HOD: {String(e.hod_status)}</div></div>
              <div className="row" style={{ gap: 6 }}>
                <StatusBadge value={e.status} />
                {e.status !== "Verified" && (
                  <>
                    <button type="button" className="btn btn-sm btn-primary" onClick={() => verify(String(e.id), "Verified")}>Verify</button>
                    <button type="button" className="btn btn-sm" onClick={() => verify(String(e.id), "Returned")}>Return</button>
                  </>
                )}
              </div>
            </div>
          ))}
        </div>
      </SectionCard>

      <div className="grid-2">
        <SectionCard title="Institutional Source Data" action={<span className="badge">Auto-synced</span>}>
          <div className="kv-grid">
            {Object.entries(instData).map(([k, v]) => (
              <div key={k}><div className="kv-key">{k.replace(/_/g, " ")}</div><div className="kv-val tabular">{String(v)}</div></div>
            ))}
          </div>
        </SectionCard>

        <SectionCard title={`Notifications (${notifs.length})`} action={<button type="button" className="btn btn-sm" onClick={openNotifs}><Bell size={13} /> View All</button>}>
          {notifs.length === 0 ? (
            <p className="text-muted" style={{ margin: 0 }}>No NAAC notifications yet.</p>
          ) : (
            <div className="stack">
              {notifs.slice(0, 4).map((n, i) => (
                <button key={i} type="button" className="list-item" onClick={openNotifs}>
                  <div><div style={{ fontWeight: 600, fontSize: 13 }}>{String(n.title)}</div><div className="text-muted" style={{ fontSize: 12.5 }}>{String(n.message)}</div></div>
                </button>
              ))}
            </div>
          )}
        </SectionCard>
      </div>
    </div>
  );
}
