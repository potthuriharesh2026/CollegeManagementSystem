"use client";

import React, { useState } from "react";
import { Award, Bell, Building2, ClipboardList, CreditCard, Users } from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { DonutChart, fmtMoney, KpiCard, SectionCard, StatusBadge, WelcomeBanner } from "@/components/ui/Primitives";

interface Props {
  data: Record<string, unknown>;
  notifs: Record<string, unknown>[];
  navigate: (moduleName: string) => void;
  openProfile: () => void;
  openNotifs: () => void;
  refresh: () => void;
}

export default function PrincipalOverview({ data, notifs, navigate, openProfile, openNotifs, refresh }: Props) {
  const [msg, setMsg] = useState("");
  const profile = (data.profile || {}) as Record<string, unknown>;
  const inst = (data.institution || {}) as Record<string, unknown>;
  const kpis = (data.kpis || {}) as Record<string, unknown>;
  const areaHealth = (Array.isArray(data.area_health) ? data.area_health : []) as Record<string, unknown>[];
  const depts = (Array.isArray(data.departments) ? data.departments : []) as Record<string, unknown>[];
  const budgets = (Array.isArray(data.budget_requests) ? data.budget_requests : []) as Record<string, unknown>[];
  const certs = (Array.isArray(data.certificates) ? data.certificates : []) as Record<string, unknown>[];
  const routes = (Array.isArray(data.transport_routes) ? data.transport_routes : []) as Record<string, unknown>[];
  const blocks = (Array.isArray(data.hostel_blocks) ? data.hostel_blocks : []) as Record<string, unknown>[];

  async function decideBudget(id: string, decision: string) {
    try {
      await boltFetch(`/api/principal/budget-requests/${id}/decide`, { method: "POST", body: JSON.stringify({ decision }) });
      setMsg(`Budget ${id} marked ${decision} (HOD notified).`);
      refresh();
    } catch (e) { setMsg(e instanceof Error ? e.message : "Action failed"); }
  }

  async function decideCert(studentId: string, certId: string, decision: string) {
    try {
      await boltFetch(`/api/principal/certificates/${studentId}/${certId}/decide`, { method: "POST", body: JSON.stringify({ decision }) });
      setMsg(`Certificate ${certId} marked ${decision} (student, parent & HOD notified).`);
      refresh();
    } catch (e) { setMsg(e instanceof Error ? e.message : "Action failed"); }
  }

  return (
    <div className="stack" style={{ gap: 18 }}>
      {msg && <div className="alert alert-info">{msg}</div>}

      <WelcomeBanner
        title={`Welcome back, ${String(profile.name || "Principal")}`}
        subtitle={`${String(inst.name || "Campus Management System")} · Academic Year: ${String(inst.academic_year || "2026-27")} · ${String(inst.semester || "")}`}
        status={String(profile.status || "Active")}
        action={<button type="button" className="btn btn-primary btn-sm" onClick={openProfile}>View Profile</button>}
      />

      <section className="kpi-grid">
        <KpiCard label="Total Students" value={String(kpis.total_students ?? 0)} sub="Active enrollment" icon={<Users size={16} />} onClick={() => navigate("Student Performance")} />
        <KpiCard label="Faculty Members" value={String(kpis.total_faculty ?? 0)} sub="Teaching staff" icon={<Users size={16} />} onClick={() => navigate("Faculty Performance")} />
        <KpiCard label="Departments" value={String(kpis.departments ?? depts.length)} sub={`${String(kpis.programmes ?? 0)} programmes`} icon={<Building2 size={16} />} onClick={() => navigate("Department Performance")} />
        <KpiCard label="Fee Collection" value={fmtMoney(Number(kpis.fee_collection ?? 0))} sub={`Due: ${fmtMoney(Number(kpis.fee_dues ?? 0))}`} icon={<CreditCard size={16} />} onClick={() => navigate("Financial Overview")} />
        <KpiCard label="Pending Approvals" value={String(kpis.pending_approvals ?? 0)} sub="Action queue" icon={<ClipboardList size={16} />} badge={<StatusBadge value={Number(kpis.pending_approvals ?? 0) > 0 ? "Pending" : "Completed"} />} onClick={() => navigate("Approvals and Escalations")} />
      </section>

      <SectionCard title="Institutional Performance Metrics" action={<span className="badge">Live Consolidated</span>}>
        <div className="grid-3">
          <DonutChart percent={Number(kpis.avg_attendance_pct ?? 0)} color="var(--color-primary)" label="Student Attendance" sub="Institution average" />
          <DonutChart percent={Number(kpis.collection_pct ?? 0)} color="var(--color-success)" label="Fee Collection" sub={`${fmtMoney(Number(kpis.fee_collection ?? 0))} collected`} />
          <DonutChart percent={Number(kpis.hostel_occupancy_pct ?? 0)} color="var(--color-accent)" label="Hostel Occupancy" sub={`${blocks.length} hostel block(s)`} />
          <DonutChart percent={Number(kpis.naac_progress_pct ?? 0)} color="var(--color-secondary)" label="NAAC Evidence" sub="Verified ratio" />
        </div>
      </SectionCard>

      <SectionCard
        title="Operational Health by Area"
        action={
          <button
            type="button"
            className="btn btn-sm btn-secondary"
            onClick={async () => {
              try {
                await boltFetch("/api/principal/results/publish", { method: "POST", body: JSON.stringify({}) });
                setMsg("Semester results approved and published to Student & Parent dashboards.");
                refresh();
              } catch (e) { setMsg(e instanceof Error ? e.message : "Failed to publish results"); }
            }}
          >
            <Award size={14} /> Approve &amp; Publish Results
          </button>
        }
      >
        <div className="table-wrap">
          <table>
            <thead><tr><th>Area</th><th>Live Summary</th><th>Status</th></tr></thead>
            <tbody>
              {areaHealth.map((a, i) => (
                <tr key={i}>
                  <td><strong>{String(a.area)}</strong></td>
                  <td className="text-muted">{String(a.summary)}</td>
                  <td><StatusBadge value={a.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>

      <div className="grid-2">
        <SectionCard title={`Budget Approvals (${budgets.length})`} action={<button type="button" className="btn btn-sm" onClick={() => navigate("Financial Overview")}>View All</button>}>
          <div className="stack">
            {budgets.map((b) => (
              <div key={String(b.id)} className="list-item" style={{ flexWrap: "wrap" }}>
                <div><div style={{ fontWeight: 600 }}>{String(b.title)}</div><div className="text-muted tabular" style={{ fontSize: 12.5 }}>{String(b.department_id)} · {fmtMoney(Number(b.amount))}</div></div>
                <div className="row" style={{ gap: 6 }}>
                  <StatusBadge value={b.status} />
                  {b.status === "Pending" && (
                    <>
                      <button type="button" className="btn btn-sm btn-primary" onClick={() => decideBudget(String(b.id), "Approved")}>Approve</button>
                      <button type="button" className="btn btn-sm btn-danger" onClick={() => decideBudget(String(b.id), "Rejected")}>Reject</button>
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard title={`Certificate Approvals (${certs.length})`} action={<button type="button" className="btn btn-sm" onClick={() => navigate("Approvals and Escalations")}>View All</button>}>
          <div className="stack">
            {certs.map((c) => (
              <div key={String(c.id)} className="list-item" style={{ flexWrap: "wrap" }}>
                <div><div style={{ fontWeight: 600 }}>{String(c.type)}</div><div className="text-muted" style={{ fontSize: 12.5 }}>{String(c.student_id)} · {String(c.purpose)}</div></div>
                <div className="row" style={{ gap: 6 }}>
                  <StatusBadge value={c.status} />
                  {c.status === "Pending" && (
                    <>
                      <button type="button" className="btn btn-sm btn-primary" onClick={() => decideCert(String(c.student_id), String(c.id), "Issued")}>Issue</button>
                      <button type="button" className="btn btn-sm btn-danger" onClick={() => decideCert(String(c.student_id), String(c.id), "Rejected")}>Reject</button>
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>
        </SectionCard>
      </div>

      <div className="grid-2">
        <SectionCard title="Transport & Hostel Snapshot">
          <div className="row" style={{ gap: 8, marginBottom: 10 }}>
            <button type="button" className="btn btn-sm" onClick={() => navigate("Hostel and Transport Overview")}>Transport ({routes.length} routes)</button>
            <button type="button" className="btn btn-sm" onClick={() => navigate("Hostel and Transport Overview")}>Hostel ({blocks.length} blocks)</button>
          </div>
          <div className="text-muted tabular" style={{ fontSize: 13 }}>
            Transport seat usage: <strong>{String(kpis.transport_occupancy_pct ?? 0)}%</strong> · Hostel bed occupancy: <strong>{String(kpis.hostel_occupancy_pct ?? 0)}%</strong>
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
