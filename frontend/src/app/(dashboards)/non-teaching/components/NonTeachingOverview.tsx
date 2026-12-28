"use client";

import React, { useState } from "react";
import { Bell, Building2, CheckCircle2, ClipboardList, FileText } from "lucide-react";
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

export default function NonTeachingOverview({ data, notifs, navigate, openProfile, openNotifs, refresh }: Props) {
  const [msg, setMsg] = useState("");
  const profile = (data.profile || {}) as Record<string, unknown>;
  const kpis = (data.kpis || {}) as Record<string, unknown>;
  const tasks = (Array.isArray(data.tasks) ? data.tasks : []) as Record<string, unknown>[];
  const reports = (Array.isArray(data.work_reports) ? data.work_reports : []) as Record<string, unknown>[];
  const duties = (Array.isArray(profile.duties) ? profile.duties : []) as string[];

  async function markTask(id: string, status: string) {
    try {
      await boltFetch(`/api/non-teaching/tasks/${id}`, { method: "PATCH", body: JSON.stringify({ status }) });
      setMsg(`Task ${id} marked ${status}.`);
      refresh();
    } catch (e) { setMsg(e instanceof Error ? e.message : "Failed"); }
  }

  return (
    <div className="stack" style={{ gap: 18 }}>
      {msg && <div className="alert alert-info">{msg}</div>}

      <WelcomeBanner
        title={`Welcome back, ${String(profile.name || "Staff")}`}
        subtitle={`${String(profile.designation || "Staff")} · Attached Duties: ${duties.length ? duties.map((d) => d.replace(/_/g, " ")).join(", ") : "Office Tasks"}`}
        status={String(profile.status || "Active")}
        action={<button type="button" className="btn btn-primary btn-sm" onClick={openProfile}>View Profile</button>}
      />

      <section className="kpi-grid">
        <KpiCard label="Assigned Tasks" value={String(kpis.assigned_tasks ?? tasks.length)} icon={<ClipboardList size={16} />} onClick={() => navigate("My Tasks")} />
        <KpiCard label="Completed Tasks" value={String(kpis.completed_tasks ?? 0)} icon={<CheckCircle2 size={16} />} tone="success" onClick={() => navigate("My Tasks")} />
        <KpiCard label="Work Reports" value={String(kpis.work_reports ?? reports.length)} icon={<FileText size={16} />} onClick={() => navigate("Reports")} />
        <KpiCard label="Transport & Hostel" value={duties.length || 1} sub="Active office duties" icon={<Building2 size={16} />} onClick={() => navigate("Transport Overview")} />
      </section>

      <div className="grid-2">
        <SectionCard title={`Assigned Tasks (${tasks.length})`}>
          <div className="stack">
            {tasks.map((t) => (
              <div key={String(t.id)} className="list-item" style={{ flexWrap: "wrap" }}>
                <div><strong>{String(t.title)}</strong><div className="text-muted tabular" style={{ fontSize: 12.5 }}>Due: {String(t.due_date)}</div></div>
                <div className="row" style={{ gap: 6 }}>
                  <StatusBadge value={t.status} />
                  {t.status !== "Completed" && (
                    <button type="button" className="btn btn-sm btn-primary" onClick={() => markTask(String(t.id), "Completed")}>Complete</button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard title={`Notifications (${notifs.length})`} action={<button type="button" className="btn btn-sm" onClick={openNotifs}><Bell size={13} /> View All</button>}>
          <div className="stack">
            {notifs.slice(0, 4).map((n, i) => (
              <button key={i} type="button" className="list-item" onClick={openNotifs}>
                <div><div style={{ fontWeight: 600, fontSize: 13 }}>{String(n.title)}</div><div className="text-muted" style={{ fontSize: 12.5 }}>{String(n.message)}</div></div>
              </button>
            ))}
          </div>
        </SectionCard>
      </div>
    </div>
  );
}
