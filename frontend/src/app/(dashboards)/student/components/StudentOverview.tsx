"use client";

import React from "react";
import { Award, Bell, BookOpen, Calendar, ClipboardCheck, ClipboardList, CreditCard } from "lucide-react";
import { DonutChart, fmtMoney, KpiCard, SectionCard, StatusBadge, WelcomeBanner } from "@/components/ui/Primitives";

interface Props {
  data: Record<string, unknown>;
  notifs: Record<string, unknown>[];
  navigate: (moduleName: string) => void;
  openProfile: () => void;
  openNotifs: () => void;
}

export default function StudentOverview({ data, notifs, navigate, openProfile, openNotifs }: Props) {
  const profile = (data.profile || {}) as Record<string, unknown>;
  const kpis = (data.kpis || {}) as Record<string, unknown>;
  const timetable = (Array.isArray(data.timetable) ? data.timetable : []) as Record<string, unknown>[];
  const attendance = (Array.isArray(data.attendance) ? data.attendance : []) as Record<string, unknown>[];
  const exams = (Array.isArray(data.exams) ? data.exams : []) as Record<string, unknown>[];
  const assignments = (Array.isArray(data.assignments) ? data.assignments : []) as Record<string, unknown>[];
  const feeSummary = (data.fee_summary || {}) as Record<string, unknown>;
  const transport = (data.transport || null) as Record<string, unknown> | null;
  const hostel = (data.hostel || null) as Record<string, unknown> | null;

  const attPct = Number(kpis.attendance_pct ?? 0);
  const feeTotal = Number(feeSummary.total_payable ?? 0);
  const feePaid = Number(feeSummary.amount_paid ?? 0);
  const feeDue = Number(feeSummary.outstanding ?? 0);
  const feePct = Number(feeSummary.settled_pct ?? 0);
  const pendingAsns = assignments.filter((a) => !a.submission);

  return (
    <div className="stack" style={{ gap: 18 }}>
      <WelcomeBanner
        title={`Welcome back, ${String(profile.name || "Student")}`}
        subtitle={`${String(profile.course || "—")} – ${String(profile.branch || "—")} · Semester ${String(profile.semester ?? "—")} · Section ${String(profile.section || "—")} (${String(profile.regulation || "")})`}
        status={String(profile.status || "Active")}
        action={
          <button type="button" className="btn btn-primary btn-sm" onClick={() => navigate("My Profile")}>
            View Full Profile
          </button>
        }
        meta={[
          ["Roll Number", profile.roll_no],
          ["Registration No.", profile.reg_no],
          ["Academic Year", profile.academic_year],
          ["Batch", profile.batch],
        ]}
      />

      <section className="kpi-grid">
        <KpiCard
          label="Attendance"
          value={`${attPct}%`}
          sub={`${String(kpis.total_attended ?? 0)}/${String(kpis.total_conducted ?? 0)} classes`}
          icon={<ClipboardCheck size={16} />}
          badge={<StatusBadge value={attPct >= 75 ? "Active" : "Overdue"} />}
          tone={attPct < 75 ? "danger" : "default"}
          onClick={() => navigate("Attendance Management")}
        />
        <KpiCard
          label="Published CGPA"
          value={kpis.cgpa != null ? String(kpis.cgpa) : "—"}
          sub={kpis.cgpa != null ? "Verified result" : "Not published yet"}
          icon={<Award size={16} />}
          onClick={() => navigate("Results and Marks")}
        />
        <KpiCard
          label="Enrolled Subjects"
          value={String(kpis.enrolled_subjects ?? 0)}
          sub="Current semester"
          icon={<BookOpen size={16} />}
          onClick={() => navigate("Academic Management")}
        />
        <KpiCard
          label="Pending Assignments"
          value={String(kpis.pending_assignments ?? 0)}
          sub={`${assignments.length} total active`}
          icon={<ClipboardList size={16} />}
          onClick={() => navigate("Assignments and Submissions")}
        />
        <KpiCard
          label="Outstanding Fees"
          value={fmtMoney(feeDue)}
          sub={feeDue > 0 ? "Payment pending" : "All settled"}
          icon={<CreditCard size={16} />}
          tone={feeDue > 0 ? "danger" : "success"}
          onClick={() => navigate("Fees and Payments")}
        />
      </section>

      <SectionCard
        title="Academic Performance & Compliance"
        subtitle="Real-time attendance against 75% threshold, fee settlement, and submission progress"
        action={<span className="badge">Live Data</span>}
      >
        <div className="grid-3" style={{ marginBottom: attendance.length ? 18 : 0 }}>
          <DonutChart
            percent={attPct}
            color={attPct >= 75 ? "var(--color-primary)" : "var(--color-danger)"}
            label="Overall Attendance"
            sub={`${String(kpis.total_attended ?? 0)} attended / ${String(kpis.total_conducted ?? 0)} conducted`}
          />
          <DonutChart
            percent={feePct}
            color="var(--color-accent)"
            label="Fee Settlement"
            sub={`${fmtMoney(feePaid)} paid · ${fmtMoney(feeDue)} due`}
          />
          <DonutChart
            percent={assignments.length ? ((assignments.length - pendingAsns.length) / assignments.length) * 100 : 100}
            color="var(--color-success)"
            label="Assignments Completed"
            sub={`${assignments.length - pendingAsns.length} of ${assignments.length} submitted`}
          />
        </div>

        {attendance.length > 0 && (
          <div style={{ paddingTop: 16, borderTop: "1px solid var(--color-border)" }}>
            <div className="row" style={{ marginBottom: 12 }}>
              <strong style={{ fontSize: 13 }}>Subject-wise Attendance vs 75% Minimum</strong>
              <span className="text-muted" style={{ fontSize: 12 }}>Dashed line = 75% institutional requirement</span>
            </div>
            <div style={{ position: "relative", display: "grid", gridTemplateColumns: `repeat(${attendance.length}, 1fr)`, gap: 14, alignItems: "end", padding: "12px 8px 4px" }}>
              <div
                style={{
                  position: "absolute",
                  left: 0,
                  right: 0,
                  bottom: `${26 + 0.75 * 112}px`,
                  borderTop: "1.5px dashed var(--color-danger)",
                  opacity: 0.6,
                  pointerEvents: "none",
                }}
              />
              {attendance.map((r, i) => {
                const pct = Math.max(0, Math.min(100, Number(r.percentage ?? 0)));
                const barH = Math.max(6, Math.round((pct / 100) * 112));
                return (
                  <div key={i} style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "flex-end", height: 162, gap: 6 }}>
                    <span className="tabular" style={{ fontSize: 11.5, fontWeight: 700, color: pct < 75 ? "var(--color-danger)" : "var(--color-primary)" }}>
                      {pct}%
                    </span>
                    <div
                      style={{
                        width: "100%",
                        maxWidth: 42,
                        height: barH,
                        borderRadius: "6px 6px 2px 2px",
                        background: pct < 75 ? "var(--color-danger)" : "var(--color-primary)",
                      }}
                    />
                    <span style={{ fontSize: 11.5, fontWeight: 600, color: "var(--color-text-secondary)" }}>
                      {String(r.subject_code)}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </SectionCard>

      <div className="grid-2">
        <SectionCard
          title={`Today's Timetable (${timetable.length})`}
          action={<button type="button" className="btn btn-sm" onClick={() => navigate("Timetable")}><Calendar size={13} /> Full Timetable</button>}
        >
          {timetable.length === 0 ? (
            <p className="text-muted" style={{ margin: 0 }}>Timetable not published yet.</p>
          ) : (
            <div className="stack">
              {timetable.map((cls, i) => (
                <div key={i} className="list-item">
                  <div>
                    <div style={{ fontWeight: 600 }}>{String(cls.subject_code)} {i === 0 ? <span className="pill ok" style={{ marginLeft: 6 }}>Next</span> : null}</div>
                    <div className="text-muted" style={{ fontSize: 12.5 }}>{String(cls.room)} · {String(cls.faculty)}</div>
                  </div>
                  <span className="badge tabular">{String(cls.day)} {String(cls.period)}</span>
                </div>
              ))}
            </div>
          )}
        </SectionCard>

        <SectionCard
          title="Subject-wise Attendance"
          action={<button type="button" className="btn btn-sm" onClick={() => navigate("Attendance Management")}>Request Correction</button>}
        >
          <div className="stack">
            {attendance.map((r, i) => {
              const pct = Number(r.percentage ?? 0);
              return (
                <div key={i} className="list-item">
                  <span style={{ fontWeight: 600 }}>{String(r.subject_code)}</span>
                  <div className="row" style={{ gap: 8 }}>
                    <span className="text-muted tabular" style={{ fontSize: 12.5 }}>{String(r.attended)}/{String(r.conducted)}</span>
                    <span className={pct < 75 ? "pill err tabular" : "pill ok tabular"}>{pct}%</span>
                  </div>
                </div>
              );
            })}
          </div>
        </SectionCard>
      </div>

      <div className="grid-2">
        <SectionCard
          title="Upcoming Examinations"
          action={<button type="button" className="btn btn-sm" onClick={() => navigate("Examination Management")}>View Examinations</button>}
        >
          {exams.length === 0 ? (
            <p className="text-muted" style={{ margin: 0 }}>No examinations published yet.</p>
          ) : (
            <div className="stack">
              {exams.map((ex, i) => (
                <div key={i} className="list-item">
                  <div>
                    <div style={{ fontWeight: 600 }}>{String(ex.name)} · {String(ex.subject_code)}</div>
                    <div className="text-muted tabular" style={{ fontSize: 12.5 }}>Date: {String(ex.date)} · Hall Ticket: {String(ex.hall_ticket || "Not released")}</div>
                  </div>
                  <StatusBadge value={ex.registered ? "Approved" : "Pending"} />
                </div>
              ))}
            </div>
          )}
        </SectionCard>

        <SectionCard
          title={`Assignments & Deadlines (${pendingAsns.length} Pending)`}
          action={<button type="button" className="btn btn-sm" onClick={() => navigate("Assignments and Submissions")}>View All</button>}
        >
          {assignments.length === 0 ? (
            <p className="text-muted" style={{ margin: 0 }}>No assignments published.</p>
          ) : (
            <div className="stack">
              {assignments.slice(0, 4).map((a, i) => (
                <div key={i} className="list-item">
                  <div>
                    <div style={{ fontWeight: 600 }}>{String(a.title)}</div>
                    <div className="text-muted tabular" style={{ fontSize: 12.5 }}>{String(a.subject_code)} · Due: {String(a.due_date)}</div>
                  </div>
                  <StatusBadge value={a.submission ? "Submitted" : "Pending"} />
                </div>
              ))}
            </div>
          )}
        </SectionCard>
      </div>

      <div className="grid-2">
        <SectionCard
          title="My Fee Summary"
          action={<button type="button" className="btn btn-sm" onClick={() => navigate("Fees and Payments")}>Fee Details</button>}
        >
          <div className="kv-grid" style={{ marginBottom: 14 }}>
            <div><div className="kv-key">Total Payable</div><div className="kv-val tabular">{fmtMoney(feeTotal)}</div></div>
            <div><div className="kv-key">Amount Paid</div><div className="kv-val tabular">{fmtMoney(feePaid)}</div></div>
            <div><div className="kv-key">Outstanding</div><div className="kv-val tabular" style={{ color: feeDue > 0 ? "var(--color-danger)" : "var(--color-success)" }}>{fmtMoney(feeDue)}</div></div>
          </div>
          <div style={{ height: 8, borderRadius: 999, background: "#E2E8F0", overflow: "hidden", marginBottom: 6 }}>
            <div style={{ height: "100%", width: `${Math.min(100, feePct)}%`, background: "var(--color-accent)" }} />
          </div>
          <span className="text-muted tabular" style={{ fontSize: 12 }}>{feePct}% settled · Verified Accountant records</span>
        </SectionCard>

        <div className="grid-2" style={{ gap: 14 }}>
          <SectionCard
            title="Transport"
            action={<StatusBadge value={transport ? transport.status : "Inactive"} />}
          >
            {transport ? (
              <div className="text-muted" style={{ fontSize: 12.5, marginBottom: 12 }}>
                Route: <strong>{String(transport.route_id)}</strong><br />
                Stop: <strong>{String(transport.stop)}</strong><br />
                Fee: <strong>{String(transport.fee_status)}</strong>
              </div>
            ) : (
              <p className="text-muted" style={{ fontSize: 12.5 }}>No transport allocated.</p>
            )}
            <button type="button" className="btn btn-sm" onClick={() => navigate("Transport Management")}>
              {transport ? "View Transport" : "Apply Transport"}
            </button>
          </SectionCard>

          <SectionCard
            title="Hostel"
            action={<StatusBadge value={hostel ? hostel.status : "Inactive"} />}
          >
            {hostel ? (
              <div className="text-muted" style={{ fontSize: 12.5, marginBottom: 12 }}>
                Block: <strong>{String(hostel.block_id)}</strong><br />
                Room: <strong>{String(hostel.room_no)} ({String(hostel.bed)})</strong><br />
                Fee: <strong>{String(hostel.fee_status)}</strong>
              </div>
            ) : (
              <p className="text-muted" style={{ fontSize: 12.5 }}>No hostel room allocated.</p>
            )}
            <button type="button" className="btn btn-sm" onClick={() => navigate("Hostel Management")}>
              {hostel ? "View Hostel" : "Apply Hostel"}
            </button>
          </SectionCard>
        </div>
      </div>

      <SectionCard
        title={`Important Notifications (${notifs.length})`}
        action={<button type="button" className="btn btn-sm" onClick={openNotifs}><Bell size={13} /> View All</button>}
      >
        {notifs.length === 0 ? (
          <p className="text-muted" style={{ margin: 0 }}>No notifications yet.</p>
        ) : (
          <div className="stack">
            {notifs.slice(0, 6).map((n, i) => (
              <button key={String(n.id ?? i)} type="button" className="list-item" onClick={openNotifs}>
                <div>
                  <div style={{ fontWeight: 600, fontSize: 13 }}>{String(n.title || "Update")}</div>
                  <div className="text-muted" style={{ fontSize: 12.5 }}>{String(n.message || "")}</div>
                </div>
                {n.source_module ? <span className="badge">{String(n.source_module)}</span> : null}
              </button>
            ))}
          </div>
        )}
      </SectionCard>
    </div>
  );
}
