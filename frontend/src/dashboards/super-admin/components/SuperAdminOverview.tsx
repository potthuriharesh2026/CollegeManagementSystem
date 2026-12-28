"use client";

import React, { useState } from "react";
import { Bell, Building2, Shield, Users } from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { KpiCard, SectionCard, StatusBadge, WelcomeBanner } from "@/components/ui/Primitives";

interface Props {
  data: Record<string, unknown>;
  notifs: Record<string, unknown>[];
  navigate: (moduleName: string) => void;
  openProfile: () => void;
  openNotifs: () => void;
  refresh: () => void;
}

export default function SuperAdminOverview({ data, notifs, navigate, openProfile, openNotifs, refresh }: Props) {
  const [msg, setMsg] = useState("");
  const profile = (data.profile || {}) as Record<string, unknown>;
  const kpis = (data.kpis || {}) as Record<string, unknown>;
  const depts = (Array.isArray(data.departments) ? data.departments : []) as Record<string, unknown>[];
  const users = (Array.isArray(data.users) ? data.users : []) as Record<string, unknown>[];
  const audits = (Array.isArray(data.audit_logs) ? data.audit_logs : []) as Record<string, unknown>[];

  async function toggleStatus(id: string, current: string) {
    const next = current === "Active" ? "Suspended" : "Active";
    try {
      await boltFetch(`/api/super-admin/users/${id}/status`, { method: "PATCH", body: JSON.stringify({ status: next }) });
      setMsg(`User ${id} status set to ${next}.`);
      refresh();
    } catch (e) { setMsg(e instanceof Error ? e.message : "Failed"); }
  }

  return (
    <div className="stack" style={{ gap: 18 }}>
      {msg && <div className="alert alert-info">{msg}</div>}

      <WelcomeBanner
        title={`Welcome back, ${String(profile.name || "Super Admin")}`}
        subtitle="Platform Governance · Accounts, Roles, Departments & Immutable Audit Log"
        status={String(profile.status || "Active")}
        action={<button type="button" className="btn btn-primary btn-sm" onClick={openProfile}>View Profile</button>}
      />

      <section className="kpi-grid">
        <KpiCard label="Total Users" value={String(kpis.total_users ?? users.length)} icon={<Users size={16} />} onClick={() => navigate("User & Staff Management")} />
        <KpiCard label="Active Accounts" value={String(kpis.active_users ?? 0)} icon={<Shield size={16} />} tone="success" onClick={() => navigate("Security & Access Control")} />
        <KpiCard label="Departments" value={String(kpis.departments ?? depts.length)} icon={<Building2 size={16} />} onClick={() => navigate("Department Management")} />
        <KpiCard label="Audit Events" value={String(kpis.audit_events ?? audits.length)} icon={<Shield size={16} />} onClick={() => navigate("Audit Logs & Activity History")} />
      </section>

      <div className="grid-2">
        <SectionCard title={`User & Role Directory (${users.length})`}>
          <div className="stack" style={{ maxHeight: 320, overflowY: "auto" }}>
            {users.map((u) => (
              <div key={String(u.id)} className="list-item" style={{ flexWrap: "wrap" }}>
                <div>
                  <strong>{String(u.name)}</strong> <span className="badge">{String(u.role)}</span>
                  <div className="text-muted" style={{ fontSize: 12.5 }}>{String(u.email)}</div>
                </div>
                <div className="row" style={{ gap: 6 }}>
                  <StatusBadge value={u.status} />
                  {u.id !== profile.id && u.role !== "super_admin" && (
                    <button type="button" className="btn btn-sm" onClick={() => toggleStatus(String(u.id), String(u.status))}>
                      {u.status === "Active" ? "Suspend" : "Activate"}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard title="Immutable Audit Log & Alerts" action={<button type="button" className="btn btn-sm" onClick={openNotifs}><Bell size={13} /> Notifs ({notifs.length})</button>}>
          <div className="stack" style={{ maxHeight: 320, overflowY: "auto" }}>
            {audits.slice(0, 8).map((a, i) => (
              <div key={i} className="list-item">
                <div><div style={{ fontWeight: 600, fontSize: 13 }}>{String(a.action)}</div><div className="text-muted tabular" style={{ fontSize: 12 }}>{String(a.actor)} · {String(a.created_at)}</div></div>
              </div>
            ))}
          </div>
        </SectionCard>
      </div>
    </div>
  );
}
