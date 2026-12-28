"use client";

import React, { useState } from "react";
import { Bell, BookOpen, CheckCircle2, CreditCard, Users } from "lucide-react";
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

export default function LibraryOverview({ data, notifs, navigate, openProfile, openNotifs, refresh }: Props) {
  const [msg, setMsg] = useState("");
  const profile = (data.profile || {}) as Record<string, unknown>;
  const inst = (data.institution || {}) as Record<string, unknown>;
  const kpis = (data.kpis || {}) as Record<string, unknown>;
  const books = (Array.isArray(data.books) ? data.books : []) as Record<string, unknown>[];
  const issues = (Array.isArray(data.issues) ? data.issues : []) as Record<string, unknown>[];
  const categories = (Array.isArray(data.categories) ? data.categories : []) as Record<string, unknown>[];
  const members = (Array.isArray(data.members) ? data.members : []) as Record<string, unknown>[];
  const policies = (data.policies || {}) as Record<string, unknown>;
  const noDues = (Array.isArray(data.no_dues_requests) ? data.no_dues_requests : []) as Record<string, unknown>[];

  const totalCopies = Number(kpis.total_copies ?? 0);
  const availCopies = Number(kpis.available_copies ?? 0);
  const availPct = totalCopies ? (availCopies / totalCopies) * 100 : 0;
  const circPct = totalCopies ? ((totalCopies - availCopies) / totalCopies) * 100 : 0;
  const returnedCount = issues.filter((i) => i.returned).length;
  const retPct = issues.length ? (returnedCount / issues.length) * 100 : 100;
  const maxCat = Math.max(1, ...categories.map((c) => Number(c.total ?? 0)));

  async function acceptReturn(memberId: string, issueId: string) {
    try {
      await boltFetch(`/api/library/return/${memberId}/${issueId}`, { method: "POST", body: JSON.stringify({}) });
      setMsg(`Returned ${issueId} — available copy restored.`);
      refresh();
    } catch (e) { setMsg(e instanceof Error ? e.message : "Return failed"); }
  }

  return (
    <div className="stack" style={{ gap: 18 }}>
      {msg && <div className="alert alert-info">{msg}</div>}

      <WelcomeBanner
        title={`Welcome back, ${String(profile.name || "Librarian")}`}
        subtitle={`Central Library · Academic Year: ${String(inst.academic_year || "2026-27")} · Loan Policy: ${String(policies.loan_days ?? 14)} days / max ${String(policies.max_books_student ?? 4)} books`}
        status="Operational"
        action={<button type="button" className="btn btn-primary btn-sm" onClick={openProfile}>View Profile</button>}
      />

      <section className="kpi-grid">
        <KpiCard label="Total Copies" value={totalCopies} sub={`${books.length} title(s)`} icon={<BookOpen size={16} />} onClick={() => navigate("Book Management")} />
        <KpiCard label="Available Copies" value={availCopies} sub="Ready for issue" icon={<CheckCircle2 size={16} />} tone="success" onClick={() => navigate("Book Management")} />
        <KpiCard label="Books Issued" value={String(kpis.issued_books ?? 0)} sub="Active loans" icon={<BookOpen size={16} />} onClick={() => navigate("Book Issue")} />
        <KpiCard label="Active Members" value={String(kpis.active_members ?? members.length)} sub="Linked accounts" icon={<Users size={16} />} onClick={() => navigate("Student Library Accounts")} />
        <KpiCard label="Pending Fines" value={fmtMoney(Number(kpis.pending_fines ?? 0))} sub={`${String(kpis.overdue_books ?? 0)} overdue`} icon={<CreditCard size={16} />} tone={Number(kpis.pending_fines ?? 0) > 0 ? "danger" : "default"} onClick={() => navigate("Fine Management")} />
      </section>

      <SectionCard title="Collection & Circulation Analytics" action={<span className="badge">Live Data</span>}>
        <div className="grid-3" style={{ marginBottom: categories.length ? 16 : 0 }}>
          <DonutChart percent={availPct} color="var(--color-success)" label="Availability" sub={`${availCopies}/${totalCopies} copies on shelf`} />
          <DonutChart percent={circPct} color="var(--color-primary)" label="In Circulation" sub={`${totalCopies - availCopies} copies borrowed`} />
          <DonutChart percent={retPct} color="var(--color-accent)" label="Return Rate" sub={`${returnedCount}/${issues.length} returned`} />
        </div>
        {categories.length > 0 && (
          <div className="stack" style={{ paddingTop: 14, borderTop: "1px solid var(--color-border)" }}>
            <strong style={{ fontSize: 13 }}>Copies by Category</strong>
            {categories.map((c, i) => (
              <ProgressBarRow
                key={i}
                label={String(c.category)}
                valueLabel={`${Number(c.available ?? 0)}/${Number(c.total ?? 0)} available`}
                percent={Math.round((Number(c.total ?? 0) / maxCat) * 100)}
              />
            ))}
          </div>
        )}
      </SectionCard>

      <div className="grid-2">
        <SectionCard title={`Circulation & Returns (${issues.length})`} action={<button type="button" className="btn btn-sm" onClick={() => navigate("Book Issue")}>Manage</button>}>
          <div className="stack">
            {issues.map((iss) => (
              <div key={String(iss.id)} className="list-item" style={{ flexWrap: "wrap" }}>
                <div><div style={{ fontWeight: 600 }}>{String(iss.book_id)} → {String(iss.member_id)}</div><div className="text-muted tabular" style={{ fontSize: 12.5 }}>Due: {String(iss.due_date)} · Fine: ₹{String(iss.fine ?? 0)}</div></div>
                <div className="row" style={{ gap: 6 }}>
                  <StatusBadge value={iss.returned ? "Completed" : "Issued"} />
                  {!iss.returned && (
                    <button type="button" className="btn btn-sm btn-primary" onClick={() => acceptReturn(String(iss.member_id), String(iss.id))}>Accept Return</button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard title={`Book Inventory (${books.length})`} action={<button type="button" className="btn btn-sm" onClick={() => navigate("Book Management")}>Add Book</button>}>
          <div className="stack">
            {books.map((b, i) => (
              <div key={i} className="list-item">
                <div><div style={{ fontWeight: 600 }}>{String(b.title)}</div><div className="text-muted" style={{ fontSize: 12.5 }}>{String(b.author)} · {String(b.category)}</div></div>
                <span className="badge tabular">{String(b.available_copies)}/{String(b.total_copies)}</span>
              </div>
            ))}
          </div>
        </SectionCard>
      </div>

      <div className="grid-2">
        <SectionCard title={`Library No-Dues Requests (${noDues.length})`} action={<button type="button" className="btn btn-sm" onClick={() => navigate("No-Dues Management")}>Open</button>}>
          <div className="stack">
            {noDues.map((nd, i) => (
              <div key={i} className="list-item">
                <span style={{ fontWeight: 600 }}>{String(nd.student_id)}</span>
                <StatusBadge value={nd.campus_no_dues ? "Cleared" : "Pending"} />
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard title={`Notifications (${notifs.length})`} action={<button type="button" className="btn btn-sm" onClick={openNotifs}><Bell size={13} /> View All</button>}>
          {notifs.length === 0 ? (
            <p className="text-muted" style={{ margin: 0 }}>No library notifications yet.</p>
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
