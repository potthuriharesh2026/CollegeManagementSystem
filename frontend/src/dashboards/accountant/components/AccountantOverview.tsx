"use client";

import React, { useState } from "react";
import { BarChart3, Bell, ClipboardList, CreditCard } from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { DonutChart, fmtMoney, KpiCard, ProgressBarRow, SectionCard, StatusBadge, WelcomeBanner } from "@/components/ui/Primitives";

interface Props {
  data: Record<string, unknown>;
  notifs: Record<string, unknown>[];
  navigate: (moduleName: string) => void;
  openProfile: () => void;
  openNotifs: () => void;
  refresh: () => void;
}

export default function AccountantOverview({ data, notifs, navigate, openProfile, openNotifs, refresh }: Props) {
  const [msg, setMsg] = useState("");
  const profile = (data.profile || {}) as Record<string, unknown>;
  const inst = (data.institution || {}) as Record<string, unknown>;
  const kpis = (data.kpis || {}) as Record<string, unknown>;
  const categories = (Array.isArray(data.categories) ? data.categories : []) as Record<string, unknown>[];
  const fees = (Array.isArray(data.fees) ? data.fees : []) as Record<string, unknown>[];
  const txns = (Array.isArray(data.transactions) ? data.transactions : []) as Record<string, unknown>[];
  const expenses = (Array.isArray(data.expenses) ? data.expenses : []) as Record<string, unknown>[];
  const payroll = (Array.isArray(data.payroll) ? data.payroll : []) as Record<string, unknown>[];
  const budgets = (Array.isArray(data.budget_requests) ? data.budget_requests : []) as Record<string, unknown>[];
  const concessions = (Array.isArray(data.concessions) ? data.concessions : []) as Record<string, unknown>[];

  const colRate = Number(kpis.collection_rate_pct ?? 0);
  const collected = Number(kpis.total_collection ?? 0);
  const dues = Number(kpis.outstanding_dues ?? 0);
  const totalExp = Number(kpis.total_expenses ?? 0);
  const payDisbursed = payroll.filter((p) => p.status === "Disbursed").length;
  const payPct = payroll.length ? (payDisbursed / payroll.length) * 100 : 100;
  const budgetTotal = Number(kpis.budget_approved ?? 0) + Number(kpis.budget_pending ?? 0);
  const budgetPct = budgetTotal ? (totalExp / budgetTotal) * 100 : 0;
  const maxCat = Math.max(1, ...categories.map((c) => Number(c.collected ?? 0) + Number(c.outstanding ?? 0)));

  async function verifyFee(id: string) {
    try {
      await boltFetch(`/api/accountant/fees/${id}/verify`, { method: "POST", body: JSON.stringify({}) });
      setMsg(`Fee ${id} verified — student, parent, HOD & exam controller notified.`);
      refresh();
    } catch (e) { setMsg(e instanceof Error ? e.message : "Failed to verify fee"); }
  }

  async function disburse(id: string) {
    try {
      await boltFetch(`/api/accountant/payroll/${id}/disburse`, { method: "POST", body: JSON.stringify({}) });
      setMsg(`Payroll ${id} disbursed.`);
      refresh();
    } catch (e) { setMsg(e instanceof Error ? e.message : "Failed to disburse payroll"); }
  }

  return (
    <div className="stack" style={{ gap: 18 }}>
      {msg && <div className="alert alert-info">{msg}</div>}

      <WelcomeBanner
        title={`Welcome back, ${String(profile.name || "Accountant")}`}
        subtitle={`Accounts Department · Financial Year: ${String(inst.academic_year || "2026-27")} · Institutional Financial Control`}
        status={String(profile.status || "Active")}
        action={<button type="button" className="btn btn-primary btn-sm" onClick={openProfile}>View Profile</button>}
      />

      <section className="kpi-grid">
        <KpiCard label="Total Collection" value={fmtMoney(collected)} sub={`${colRate}% collected`} icon={<CreditCard size={16} />} tone="success" onClick={() => navigate("Payment Collection")} />
        <KpiCard label="Outstanding Dues" value={fmtMoney(dues)} sub={dues > 0 ? "Pending balances" : "All cleared"} icon={<CreditCard size={16} />} tone={dues > 0 ? "danger" : "success"} onClick={() => navigate("Outstanding Dues")} />
        <KpiCard label="Pending Txns" value={String(kpis.pending_transactions ?? 0)} sub="Require verification" icon={<ClipboardList size={16} />} onClick={() => navigate("Payment Gateway Transactions")} />
        <KpiCard label="Total Expenses" value={fmtMoney(totalExp)} sub={`${expenses.length} recorded`} icon={<BarChart3 size={16} />} onClick={() => navigate("Expenses")} />
        <KpiCard label="Payroll Period" value={fmtMoney(Number(kpis.payroll_total ?? 0))} sub={`${payDisbursed}/${payroll.length} disbursed`} icon={<CreditCard size={16} />} onClick={() => navigate("Payroll")} />
      </section>

      <SectionCard title="Financial Analytics & Category Collection" action={<span className="badge">Verified Records</span>}>
        <div className="grid-3" style={{ marginBottom: categories.length ? 16 : 0 }}>
          <DonutChart percent={colRate} color="var(--color-success)" label="Fee Collection Rate" sub={`${fmtMoney(collected)} collected`} />
          <DonutChart percent={payPct} color="var(--color-primary)" label="Payroll Disbursed" sub={`${payDisbursed}/${payroll.length} processed`} />
          <DonutChart percent={Math.min(100, budgetPct)} color="var(--color-accent)" label="Budget Utilization" sub={`${fmtMoney(totalExp)} spent`} />
        </div>
        {categories.length > 0 && (
          <div className="stack" style={{ paddingTop: 14, borderTop: "1px solid var(--color-border)" }}>
            <strong style={{ fontSize: 13 }}>Collection by Fee Category</strong>
            {categories.map((c, i) => {
              const col = Number(c.collected ?? 0);
              const out = Number(c.outstanding ?? 0);
              return (
                <ProgressBarRow
                  key={i}
                  label={String(c.category)}
                  valueLabel={`Collected: ${fmtMoney(col)} · Due: ${fmtMoney(out)}`}
                  percent={Math.round((col / maxCat) * 100)}
                  color="var(--color-primary)"
                />
              );
            })}
          </div>
        )}
      </SectionCard>

      <div className="grid-2">
        <SectionCard title="Fee Accounts & Verification" action={<span className="badge tabular">{fees.length} items</span>}>
          <div className="stack">
            {fees.map((f) => {
              const rem = Number(f.amount) - Number(f.paid);
              return (
                <div key={String(f.id)} className="list-item" style={{ flexWrap: "wrap" }}>
                  <div>
                    <div style={{ fontWeight: 600 }}>{String(f.head)}</div>
                    <div className="text-muted tabular" style={{ fontSize: 12.5 }}>{String(f.student_id)} · Due: {fmtMoney(rem)}</div>
                  </div>
                  <div className="row" style={{ gap: 6 }}>
                    <StatusBadge value={f.status} />
                    {rem > 0 && (
                      <button type="button" className="btn btn-sm btn-primary" onClick={() => verifyFee(String(f.id))}>Verify Payment</button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </SectionCard>

        <SectionCard title={`Recent Transactions (${txns.length})`} action={<button type="button" className="btn btn-sm" onClick={() => navigate("Payment Gateway Transactions")}>View All</button>}>
          <div className="stack">
            {txns.slice(0, 5).map((t, i) => (
              <div key={i} className="list-item">
                <div>
                  <div style={{ fontWeight: 600 }}>{String(t.id)} · {String(t.category)}</div>
                  <div className="text-muted tabular" style={{ fontSize: 12.5 }}>{String(t.student_id)} · {String(t.method)} · {String(t.date)}</div>
                </div>
                <div className="row" style={{ gap: 8 }}>
                  <strong className="tabular">{fmtMoney(Number(t.amount))}</strong>
                  <StatusBadge value={t.status} />
                </div>
              </div>
            ))}
          </div>
        </SectionCard>
      </div>

      <div className="grid-2">
        <SectionCard title="Payroll, Budgets & Concessions" action={<button type="button" className="btn btn-sm" onClick={() => navigate("Payroll")}>Manage</button>}>
          <div className="stack">
            {payroll.map((p) => (
              <div key={String(p.id)} className="list-item">
                <div><div style={{ fontWeight: 600 }}>{String(p.employee_id)} ({String(p.month)})</div><div className="text-muted tabular" style={{ fontSize: 12.5 }}>{fmtMoney(Number(p.gross))}</div></div>
                <div className="row" style={{ gap: 6 }}>
                  <StatusBadge value={p.status} />
                  {p.status !== "Disbursed" && (
                    <button type="button" className="btn btn-sm btn-primary" onClick={() => disburse(String(p.id))}>Disburse</button>
                  )}
                </div>
              </div>
            ))}
            {budgets.slice(0, 2).map((b, i) => (
              <div key={`b-${i}`} className="list-item">
                <div><div style={{ fontWeight: 600 }}>Budget: {String(b.title)}</div><div className="text-muted tabular" style={{ fontSize: 12.5 }}>{fmtMoney(Number(b.amount))}</div></div>
                <StatusBadge value={b.status} />
              </div>
            ))}
            {concessions.slice(0, 1).map((c, i) => (
              <div key={`c-${i}`} className="list-item">
                <div><div style={{ fontWeight: 600 }}>Concession: {String(c.type)}</div><div className="text-muted tabular" style={{ fontSize: 12.5 }}>{fmtMoney(Number(c.amount))}</div></div>
                <StatusBadge value={c.status} />
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard title={`Notifications (${notifs.length})`} action={<button type="button" className="btn btn-sm" onClick={openNotifs}><Bell size={13} /> View All</button>}>
          {notifs.length === 0 ? (
            <p className="text-muted" style={{ margin: 0 }}>No financial notifications yet.</p>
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
