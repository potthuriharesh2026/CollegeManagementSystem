"use client";

import React, { useState } from "react";
import { Award, Bell, BookOpen, ClipboardCheck, ClipboardList, Users } from "lucide-react";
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

export default function HodOverview({ data, notifs, navigate, openProfile, openNotifs, refresh }: Props) {
  const [msg, setMsg] = useState("");
  const profile = (data.profile || {}) as Record<string, unknown>;
  const dept = (data.department || {}) as Record<string, unknown>;
  const inst = (data.institution || {}) as Record<string, unknown>;
  const kpis = (data.kpis || {}) as Record<string, unknown>;
  const faculty = (Array.isArray(data.faculty) ? data.faculty : []) as Record<string, unknown>[];
  const results = (Array.isArray(data.results) ? data.results : []) as Record<string, unknown>[];
  const attendance = (Array.isArray(data.attendance) ? data.attendance : []) as Record<string, unknown>[];
  const marks = (Array.isArray(data.internal_marks) ? data.internal_marks : []) as Record<string, unknown>[];
  const exams = (Array.isArray(data.exams) ? data.exams : []) as Record<string, unknown>[];
  const leaves = (Array.isArray(data.faculty_leaves) ? data.faculty_leaves : []) as Record<string, unknown>[];
  const reqs = (Array.isArray(data.student_requests) ? data.student_requests : []) as Record<string, unknown>[];
  const naac = (Array.isArray(data.naac_evidence) ? data.naac_evidence : []) as Record<string, unknown>[];
  const budgets = (Array.isArray(data.budget_requests) ? data.budget_requests : []) as Record<string, unknown>[];
  const transport = (Array.isArray(data.transport_overview) ? data.transport_overview : []) as Record<string, unknown>[];
  const hostel = (Array.isArray(data.hostel_overview) ? data.hostel_overview : []) as Record<string, unknown>[];

  const avgAtt = Number(kpis.avg_attendance_pct ?? 0);
  const naacVerified = naac.filter((n) => n.hod_status === "Verified").length;
  const naacPct = naac.length ? (naacVerified / naac.length) * 100 : 100;
  const leavesDone = leaves.filter((l) => l.status !== "Pending").length;
  const leavesPct = leaves.length ? (leavesDone / leaves.length) * 100 : 100;

  async function decideLeave(id: string, decision: string) {
    let reason = "";
    if (decision === "Rejected" || decision === "Returned") {
      reason = (window.prompt(`Enter written reason to ${decision}:`) || "").trim();
      if (!reason) { setMsg(`${decision} requires a written reason.`); return; }
    }
    try {
      await boltFetch(`/api/hod/faculty-leaves/${id}/decide`, { method: "POST", body: JSON.stringify({ decision, reason }) });
      setMsg(`Leave ${id} marked ${decision} (faculty & principal notified).`);
      refresh();
    } catch (e) { setMsg(e instanceof Error ? e.message : "Action failed"); }
  }

  async function decideNaac(id: string, decision: string) {
    let reason = "";
    if (decision === "Rejected" || decision === "Returned") {
      reason = (window.prompt(`Enter written reason to ${decision}:`) || "").trim();
      if (!reason) { setMsg(`${decision} requires a written reason.`); return; }
    }
    try {
      await boltFetch(`/api/hod/naac/${id}/decide`, { method: "POST", body: JSON.stringify({ decision, reason }) });
      setMsg(`NAAC evidence ${id} marked ${decision} (faculty & NAAC notified).`);
      refresh();
    } catch (e) { setMsg(e instanceof Error ? e.message : "Action failed"); }
  }

  return (
    <div className="stack" style={{ gap: 18 }}>
      {msg && <div className="alert alert-info">{msg}</div>}

      <WelcomeBanner
        title={`Welcome back, ${String(profile.name || "HOD")}`}
        subtitle={`Department: ${String(dept.name || "—")} (${String(dept.code || "—")}) · Academic Year: ${String(inst.academic_year || "2026-27")} · ${String(inst.semester || "")}`}
        status={String(profile.status || "Active")}
        action={<button type="button" className="btn btn-primary btn-sm" onClick={openProfile}>View Profile</button>}
      />

      <section className="kpi-grid">
        <KpiCard label="Total Students" value={String(kpis.student_count ?? 0)} sub="Department strength" icon={<Users size={16} />} onClick={() => navigate("Department Students")} />
        <KpiCard label="Faculty Members" value={String(kpis.faculty_count ?? 0)} sub="Department staff" icon={<Users size={16} />} onClick={() => navigate("Department Faculty")} />
        <KpiCard label="Active Subjects" value={String(kpis.active_subjects ?? 0)} sub="Current semester" icon={<BookOpen size={16} />} onClick={() => navigate("Subject Allocation")} />
        <KpiCard label="Avg Attendance" value={`${avgAtt}%`} sub={`${String(kpis.shortage_count ?? 0)} shortage(s)`} icon={<ClipboardCheck size={16} />} tone={avgAtt < 75 ? "danger" : "default"} onClick={() => navigate("Attendance Monitoring")} />
        <KpiCard label="Pending Tasks" value={String(kpis.pending_tasks ?? 0)} sub="Require attention" icon={<ClipboardList size={16} />} badge={<StatusBadge value={Number(kpis.pending_tasks ?? 0) > 0 ? "Pending" : "Completed"} />} onClick={() => navigate("Faculty Leave and Requests")} />
        <KpiCard label="NAAC Evidence" value={`${naacVerified}/${naac.length}`} sub="Verified items" icon={<Award size={16} />} onClick={() => navigate("NAAC Data and Evidence")} />
      </section>

      <SectionCard title="Department Performance & Compliance" action={<span className="badge">Live Data</span>}>
        <div className="grid-3" style={{ marginBottom: results.length ? 16 : 0 }}>
          <DonutChart percent={avgAtt} color={avgAtt >= 75 ? "var(--color-primary)" : "var(--color-danger)"} label="Department Attendance" sub={`${String(kpis.shortage_count ?? 0)} record(s) below 75%`} />
          <DonutChart percent={naacPct} color="var(--color-success)" label="NAAC Verification" sub={`${naacVerified}/${naac.length} verified`} />
          <DonutChart percent={leavesPct} color="var(--color-accent)" label="Leaves Processed" sub={`${leavesDone}/${leaves.length} reviewed`} />
        </div>
        {results.length > 0 && (
          <div style={{ paddingTop: 14, borderTop: "1px solid var(--color-border)" }}>
            <strong style={{ fontSize: 13 }}>Semester SGPA Trend</strong>
            <div style={{ display: "grid", gridTemplateColumns: `repeat(${results.length}, minmax(80px, 130px))`, gap: 16, alignItems: "end", height: 120, paddingTop: 12 }}>
              {results.map((r, i) => {
                const sgpa = Number(r.sgpa ?? 0);
                const h = Math.max(12, Math.round((sgpa / 10) * 84));
                return (
                  <div key={i} style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 4 }}>
                    <span className="tabular" style={{ fontSize: 12, fontWeight: 700, color: "var(--color-primary)" }}>{sgpa}</span>
                    <div style={{ width: 40, height: h, borderRadius: "6px 6px 2px 2px", background: "var(--color-primary)" }} />
                    <span style={{ fontSize: 11.5, fontWeight: 600, color: "var(--color-text-secondary)" }}>Sem {String(r.semester)}</span>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </SectionCard>

      <div className="grid-2">
        <SectionCard title={`Faculty Leave Requests (${leaves.length})`} action={<StatusBadge value={`${String(kpis.pending_leaves ?? 0)} Pending`} />}>
          {leaves.length === 0 ? (
            <p className="text-muted" style={{ margin: 0 }}>No faculty leave requests.</p>
          ) : (
            <div className="stack">
              {leaves.map((l) => (
                <div key={String(l.id)} className="list-item" style={{ flexWrap: "wrap" }}>
                  <div>
                    <div style={{ fontWeight: 600 }}>{String(l.reason)} ({String(l.user_id)})</div>
                    <div className="text-muted tabular" style={{ fontSize: 12.5 }}>{String(l.from_date)} to {String(l.to_date)}</div>
                  </div>
                  <div className="row" style={{ gap: 6 }}>
                    <StatusBadge value={l.status} />
                    {l.status === "Pending" && (
                      <>
                        <button type="button" className="btn btn-sm btn-primary" onClick={() => decideLeave(String(l.id), "Approved")}>Approve</button>
                        <button type="button" className="btn btn-sm btn-danger" onClick={() => decideLeave(String(l.id), "Rejected")}>Reject</button>
                      </>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </SectionCard>

        <SectionCard title={`NAAC Evidence Review (${naac.length})`} action={<button type="button" className="btn btn-sm" onClick={() => navigate("NAAC Data and Evidence")}>Open NAAC</button>}>
          <div className="stack">
            {naac.map((e) => (
              <div key={String(e.id)} className="list-item" style={{ flexWrap: "wrap" }}>
                <div>
                  <div style={{ fontWeight: 600 }}>{String(e.title)}</div>
                  <div className="text-muted" style={{ fontSize: 12.5 }}>{String(e.criterion)} · By {String(e.submitted_by)}</div>
                </div>
                <div className="row" style={{ gap: 6 }}>
                  <StatusBadge value={e.hod_status} />
                  {e.hod_status === "Pending" && (
                    <>
                      <button type="button" className="btn btn-sm btn-primary" onClick={() => decideNaac(String(e.id), "Verified")}>Verify</button>
                      <button type="button" className="btn btn-sm" onClick={() => decideNaac(String(e.id), "Returned")}>Return</button>
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>
        </SectionCard>
      </div>

      <div className="grid-2">
        <SectionCard title={`Department Faculty (${faculty.length})`} action={<button type="button" className="btn btn-sm" onClick={() => navigate("Department Faculty")}>View All</button>}>
          <div className="stack">
            {faculty.map((f, i) => (
              <div key={i} className="list-item">
                <div>
                  <div style={{ fontWeight: 600 }}>{String(f.name)}</div>
                  <div className="text-muted" style={{ fontSize: 12.5 }}>{String(f.designation)} · {String(f.emp_id || f.id)}</div>
                </div>
                <StatusBadge value={f.status} />
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard title="Student Attendance & Assessments" action={<button type="button" className="btn btn-sm" onClick={() => navigate("Attendance Monitoring")}>Monitor</button>}>
          <div className="stack">
            {attendance.slice(0, 4).map((a, i) => {
              const pct = Number(a.percentage ?? 0);
              return (
                <div key={i} className="list-item">
                  <span style={{ fontWeight: 600 }}>{String(a.subject_code)} · {String(a.student_id)}</span>
                  <span className={pct < 75 ? "pill err tabular" : "pill ok tabular"}>{pct}%</span>
                </div>
              );
            })}
            <div className="text-muted tabular" style={{ fontSize: 12.5 }}>
              Internal marks submitted: <strong>{marks.length}</strong> · Upcoming exams: <strong>{exams.length}</strong>
            </div>
          </div>
        </SectionCard>
      </div>

      <div className="grid-2">
        <SectionCard title="Requests, Budgets & Campus Welfare">
          <div className="stack">
            {reqs.slice(0, 2).map((r, i) => (
              <div key={i} className="list-item">
                <div><div style={{ fontWeight: 600 }}>{String(r.category)}</div><div className="text-muted" style={{ fontSize: 12.5 }}>{String(r.description)}</div></div>
                <StatusBadge value={r.status} />
              </div>
            ))}
            {budgets.slice(0, 2).map((b, i) => (
              <div key={`b-${i}`} className="list-item">
                <div><div style={{ fontWeight: 600 }}>Budget: {String(b.title)}</div><div className="text-muted tabular" style={{ fontSize: 12.5 }}>{fmtMoney(Number(b.amount))}</div></div>
                <StatusBadge value={b.status} />
              </div>
            ))}
            <div className="row" style={{ gap: 8 }}>
              <button type="button" className="btn btn-sm" onClick={() => navigate("Department Resources")}>Transport ({transport.length})</button>
              <button type="button" className="btn btn-sm" onClick={() => navigate("Department Resources")}>Hostel ({hostel.length})</button>
            </div>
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
