"use client";

import React from "react";
import { Bell, Building2, Bus, ClipboardCheck, CreditCard } from "lucide-react";
import { fmtMoney, KpiCard, SectionCard, StatusBadge, WelcomeBanner } from "@/components/ui/Primitives";

interface Props {
  data: Record<string, unknown>;
  notifs: Record<string, unknown>[];
  navigate: (moduleName: string) => void;
  openProfile: () => void;
  openNotifs: () => void;
}

export default function ParentOverview({ data, notifs, navigate, openProfile, openNotifs }: Props) {
  const profile = (data.profile || {}) as Record<string, unknown>;
  const kpis = (data.kpis || {}) as Record<string, unknown>;
  const children = (Array.isArray(data.children) ? data.children : []) as Record<string, unknown>[];
  const comms = (Array.isArray(data.communications) ? data.communications : []) as Record<string, unknown>[];
  const ptms = (Array.isArray(data.ptm_requests) ? data.ptm_requests : []) as Record<string, unknown>[];

  return (
    <div className="stack" style={{ gap: 18 }}>
      <WelcomeBanner
        title={`Welcome back, ${String(profile.name || "Parent")}`}
        subtitle={`Guardian Portal · Following ${String(kpis.linked_children ?? children.length)} linked student record(s)`}
        status={String(profile.status || "Active")}
        action={<button type="button" className="btn btn-primary btn-sm" onClick={openProfile}>View Profile</button>}
      />

      {children.map((ch, idx) => {
        const stu = (ch.student || {}) as Record<string, unknown>;
        const att = Number(ch.attendance_pct ?? 0);
        const due = Number(ch.fee_due ?? 0);
        return (
          <SectionCard
            key={idx}
            title={`${String(stu.name)} (${String(stu.roll_no)})`}
            subtitle={`${String(stu.course)} – ${String(stu.branch)} · Semester ${String(stu.semester)}`}
            action={<StatusBadge value={att >= 75 ? "Active" : "Overdue"} />}
          >
            <div className="kpi-grid">
              <KpiCard label="Attendance" value={`${att}%`} sub={att >= 75 ? "Above 75% threshold" : "Below 75%"} icon={<ClipboardCheck size={16} />} tone={att < 75 ? "danger" : "default"} onClick={() => navigate("Attendance Monitoring")} />
              <KpiCard label="Fee Due" value={fmtMoney(due)} sub={due > 0 ? "Pending balance" : "All settled"} icon={<CreditCard size={16} />} tone={due > 0 ? "danger" : "success"} onClick={() => navigate("Fee Status and Payments")} />
              <KpiCard label="Transport" value={ch.transport ? "Allocated" : "None"} icon={<Bus size={16} />} onClick={() => navigate("Transport Details")} />
              <KpiCard label="Hostel" value={ch.hostel ? "Allocated" : "None"} icon={<Building2 size={16} />} onClick={() => navigate("Hostel Details")} />
            </div>
          </SectionCard>
        );
      })}

      <div className="grid-2">
        <SectionCard title="Enquiries & PTM Requests" action={<button type="button" className="btn btn-sm" onClick={() => navigate("Communication and Enquiries")}>View All</button>}>
          <div className="stack">
            {comms.slice(0, 3).map((c, i) => (
              <div key={i} className="list-item">
                <div><strong>{String(c.subject)}</strong><div className="text-muted" style={{ fontSize: 12.5 }}>{String(c.message)}</div></div>
                <StatusBadge value={c.status} />
              </div>
            ))}
            {ptms.slice(0, 2).map((p, i) => (
              <div key={`p-${i}`} className="list-item">
                <div><strong>PTM: {String(p.topic)}</strong><div className="text-muted tabular" style={{ fontSize: 12.5 }}>{String(p.preferred_date)}</div></div>
                <StatusBadge value={p.status} />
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
