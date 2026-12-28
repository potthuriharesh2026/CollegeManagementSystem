"use client";

import React, { useEffect, useMemo, useState } from "react";
import { ArrowUpDown, ChevronLeft, ChevronRight, Search, X } from "lucide-react";

export function prettyKey(key: string): string {
  return key.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export function fmtMoney(n: number): string {
  return `₹${Number(n || 0).toLocaleString("en-IN")}`;
}

export function statusVariant(val: unknown): "ok" | "warn" | "err" | "info" | "" {
  const s = String(val ?? "").trim().toLowerCase();
  if (["active", "paid", "approved", "verified", "confirmed & verified", "issued", "completed", "ready", "published", "allocated", "cleared", "confirmed", "on track", "operational", "eligible", "acknowledged", "present", "approved leave", "evaluated", "payment verified", "all clear", "pass", "passed", "good standing", "allocation confirmed", "room allocated", "resolved", "checked in", "available", "available for collection", "collected", "digital available", "licensed", "open access"].includes(s)) {
    return "ok";
  }
  if (["pending", "partial", "partially paid", "in progress", "open", "submitted", "requested", "scheduled", "registration", "under review", "under verification", "resubmission required", "awaiting principal approval", "attention required", "draft", "assigned", "condonation band", "subject shortage", "more information required", "payment pending", "under processing", "rescheduled", "evaluated (not published)", "not published yet", "promoted (with backlog)", "waitlisted", "checked out", "due soon", "due today", "waiting for availability", "low stock", "waiting queue", "reference only", "borrowing limit reached"].includes(s)) {
    return "warn";
  }
  if (["rejected", "suspended", "overdue", "referred", "returned", "critical issue", "failed", "cancelled", "inactive", "not eligible", "blocked", "true", "absent", "shortage", "shortage alert", "attendance shortage", "fee due", "ineligible", "fail", "discontinued", "out of stock", "not cleared", "expired", "unpaid", "borrowing restricted (unpaid fines)"].includes(s)) {
    return "err";
  }
  return "info";
}

export function StatusBadge({ value }: { value: unknown }) {
  const variant = statusVariant(value);
  return <span className={`pill ${variant}`}>{String(value ?? "—")}</span>;
}

export function renderValue(key: string, val: unknown): React.ReactNode {
  if (val === null || val === undefined || val === "") return <span className="text-muted">—</span>;
  if (typeof val === "boolean") return <span className={`pill ${val ? "ok" : ""}`}>{val ? "Yes" : "No"}</span>;
  if (["status", "hod_status", "fee_status", "hall_ticket", "decision", "stage"].includes(key)) {
    return <StatusBadge value={val} />;
  }
  if (typeof val === "object") return <code>{JSON.stringify(val)}</code>;
  return <span className="tabular">{String(val)}</span>;
}

export function KpiCard({
  label,
  value,
  sub,
  icon,
  badge,
  onClick,
  tone,
}: {
  label: string;
  value: React.ReactNode;
  sub?: string;
  icon?: React.ReactNode;
  badge?: React.ReactNode;
  onClick?: () => void;
  tone?: "danger" | "success" | "default";
}) {
  const valStyle: React.CSSProperties =
    tone === "danger"
      ? { color: "var(--color-danger)" }
      : tone === "success"
      ? { color: "var(--color-success)" }
      : {};

  const inner = (
    <>
      <div className="kpi-top">
        <span className="kpi-label">{label}</span>
        {icon ? <span className="kpi-icon">{icon}</span> : null}
      </div>
      <div className="kpi-value" style={valStyle}>{value}</div>
      <div className="row" style={{ gap: 6 }}>
        {sub ? <span className="kpi-sub">{sub}</span> : <span />}
        {badge}
      </div>
    </>
  );

  if (onClick) {
    return (
      <button type="button" className="kpi-card" onClick={onClick}>
        {inner}
      </button>
    );
  }
  return <div className="kpi-card">{inner}</div>;
}

export function WelcomeBanner({
  title,
  subtitle,
  status = "Active",
  action,
  meta,
}: {
  title: string;
  subtitle: string;
  status?: string;
  action?: React.ReactNode;
  meta?: [string, unknown][];
}) {
  return (
    <section className="cms-welcome-card">
      <div className="row" style={{ alignItems: "flex-start" }}>
        <div>
          <h1 className="page-title">{title}</h1>
          <p className="text-muted" style={{ margin: "4px 0 0" }}>{subtitle}</p>
        </div>
        <div className="row" style={{ gap: 8 }}>
          <StatusBadge value={status} />
          {action}
        </div>
      </div>
      {meta && meta.length > 0 && (
        <div className="cms-welcome-meta">
          {meta.map(([k, v]) => (
            <div key={k}>
              <div className="kv-key">{k}</div>
              <div className="kv-val tabular">{String(v ?? "—")}</div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

export function SectionCard({
  title,
  subtitle,
  action,
  children,
}: {
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section className="card">
      <div className="row" style={{ marginBottom: 14 }}>
        <div>
          <h2 className="section-title">{title}</h2>
          {subtitle ? <div className="text-muted" style={{ fontSize: 12.5 }}>{subtitle}</div> : null}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}

export function DonutChart({
  percent,
  color = "var(--color-primary)",
  label,
  sub,
}: {
  percent: number;
  color?: string;
  label: string;
  sub: string;
}) {
  const r = 36;
  const c = 2 * Math.PI * r;
  const clamped = Math.max(0, Math.min(100, percent));
  const dash = (clamped / 100) * c;
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 14, padding: 12, borderRadius: "var(--radius-md)", border: "1px solid var(--color-border)", background: "var(--color-surface-subtle)" }}>
      <svg width="84" height="84" viewBox="0 0 96 96" aria-label={label}>
        <circle cx="48" cy="48" r={r} fill="none" stroke="#E2E8F0" strokeWidth="10" />
        <circle
          cx="48"
          cy="48"
          r={r}
          fill="none"
          stroke={color}
          strokeWidth="10"
          strokeDasharray={`${dash} ${c}`}
          strokeLinecap="round"
          transform="rotate(-90 48 48)"
        />
        <text x="48" y="53" textAnchor="middle" fontSize="15" fontWeight="700" fill="#172B4D" className="tabular">
          {Math.round(clamped)}%
        </text>
      </svg>
      <div>
        <div style={{ fontWeight: 600, fontSize: 14, color: "var(--color-text)" }}>{label}</div>
        <div className="text-muted" style={{ fontSize: 12.5 }}>{sub}</div>
      </div>
    </div>
  );
}

export function ProgressBarRow({
  label,
  valueLabel,
  percent,
  color = "var(--color-primary)",
}: {
  label: string;
  valueLabel: string;
  percent: number;
  color?: string;
}) {
  const clamped = Math.max(0, Math.min(100, percent));
  return (
    <div>
      <div className="row" style={{ fontSize: 12.5, marginBottom: 4 }}>
        <strong style={{ fontWeight: 600 }}>{label}</strong>
        <span className="text-muted tabular">{valueLabel}</span>
      </div>
      <div style={{ height: 8, borderRadius: 999, background: "#E2E8F0", overflow: "hidden" }}>
        <div style={{ width: `${clamped}%`, height: "100%", background: color, borderRadius: 999 }} />
      </div>
    </div>
  );
}

export function DataTable({
  title,
  rows,
  pageSize = 8,
  externalSearch = "",
}: {
  title: string;
  rows: Record<string, unknown>[];
  pageSize?: number;
  externalSearch?: string;
}) {
  const [query, setQuery] = useState("");
  const [sortKey, setSortKey] = useState<string>("");
  const [sortAsc, setSortAsc] = useState(true);
  const [page, setPage] = useState(1);

  const cols = useMemo(
    () => Array.from(new Set(rows.flatMap((r) => Object.keys(r)))).slice(0, 8),
    [rows]
  );

  const effectiveQuery = (query || externalSearch).trim().toLowerCase();

  const filtered = useMemo(() => {
    const base = !effectiveQuery
      ? rows
      : rows.filter((r) =>
          Object.values(r).some((v) => String(v ?? "").toLowerCase().includes(effectiveQuery))
        );
    if (!sortKey) return base;
    return [...base].sort((a, b) => {
      const av = String(a[sortKey] ?? "");
      const bv = String(b[sortKey] ?? "");
      return sortAsc ? av.localeCompare(bv, undefined, { numeric: true }) : bv.localeCompare(av, undefined, { numeric: true });
    });
  }, [rows, effectiveQuery, sortKey, sortAsc]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const slice = filtered.slice((safePage - 1) * pageSize, safePage * pageSize);

  return (
    <section className="card">
      <div className="row" style={{ marginBottom: 12 }}>
        <div className="row" style={{ gap: 8 }}>
          <h2 className="section-title">{title}</h2>
          <span className="badge tabular">{filtered.length} records</span>
        </div>
        {rows.length > 0 && (
          <div className="cms-search-box" style={{ display: "flex", width: 220 }}>
            <Search size={14} />
            <input
              type="search"
              placeholder="Filter rows..."
              value={query}
              onChange={(e) => { setQuery(e.target.value); setPage(1); }}
            />
          </div>
        )}
      </div>

      {filtered.length === 0 ? (
        <div className="text-muted" style={{ padding: "18px 0", textAlign: "center" }}>
          No matching records found.
        </div>
      ) : (
        <>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  {cols.map((c) => (
                    <th key={c}>
                      <button
                        type="button"
                        onClick={() => {
                          if (sortKey === c) setSortAsc((v) => !v);
                          else { setSortKey(c); setSortAsc(true); }
                        }}
                      >
                        <span>{prettyKey(c)}</span>
                        <ArrowUpDown size={11} />
                      </button>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {slice.map((row, idx) => (
                  <tr key={String(row.id ?? idx)}>
                    {cols.map((c) => (
                      <td key={c}>{renderValue(c, row[c])}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {totalPages > 1 && (
            <div className="row" style={{ marginTop: 12 }}>
              <span className="text-muted tabular" style={{ fontSize: 12 }}>
                Page {safePage} of {totalPages}
              </span>
              <div className="row" style={{ gap: 6 }}>
                <button
                  type="button"
                  className="btn btn-sm"
                  disabled={safePage <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  <ChevronLeft size={14} /> Prev
                </button>
                <button
                  type="button"
                  className="btn btn-sm"
                  disabled={safePage >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                >
                  Next <ChevronRight size={14} />
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
}

export function Modal({
  open,
  title,
  onClose,
  children,
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  children: React.ReactNode;
}) {
  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKeyDown);
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = previousOverflow;
    };
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div
      className="cms-modal-backdrop"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label={title}
    >
      <div className="cms-modal" onClick={(e) => e.stopPropagation()}>
        <div className="cms-modal-head">
          <h2 className="section-title">{title}</h2>
          <button type="button" className="cms-icon-btn" onClick={onClose} aria-label="Close" autoFocus>
            <X size={16} />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}
