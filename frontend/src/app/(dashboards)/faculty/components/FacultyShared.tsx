"use client";

import React from "react";
import { AlertCircle, Download, Inbox, Info, Lock, Printer } from "lucide-react";
import { Modal } from "@/components/ui/Primitives";

export type FacultyRecord = Record<string, unknown>;

export function asArray(val: unknown): FacultyRecord[] {
  return Array.isArray(val) ? (val as FacultyRecord[]) : [];
}

export function str(val: unknown, fallback = "—"): string {
  if (val === null || val === undefined || val === "") return fallback;
  return String(val);
}

export function num(val: unknown, fallback = 0): number {
  const n = Number(val);
  return Number.isFinite(n) ? n : fallback;
}

export function csvDownload(filename: string, headers: string[], rows: (string | number)[][]) {
  const escape = (v: string | number) => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const csv = [headers.map(escape).join(","), ...rows.map((r) => r.map(escape).join(","))].join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function PageHeader({
  title,
  subtitle,
  badge = "Live Module",
  readOnly,
  action,
}: {
  title: string;
  subtitle: string;
  badge?: string;
  readOnly?: boolean;
  action?: React.ReactNode;
}) {
  return (
    <div className="cms-page-head">
      <div>
        <h1 className="page-title">{title}</h1>
        <p className="text-muted" style={{ margin: "2px 0 0" }}>{subtitle}</p>
      </div>
      <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
        {readOnly && (
          <span className="pill info" style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
            <Lock size={11} /> Official Record (Read-Only)
          </span>
        )}
        <span className="badge">{badge}</span>
        {action}
      </div>
    </div>
  );
}

export function PendingApiBanner({
  endpoints,
  note,
}: {
  endpoints: string[];
  note?: string;
}) {
  return (
    <div
      className="alert alert-info"
      style={{
        display: "flex",
        alignItems: "flex-start",
        gap: 10,
        fontSize: 12.5,
      }}
    >
      <Info size={16} style={{ flexShrink: 0, marginTop: 2 }} />
      <div>
        <strong>Backend integration pending</strong> — {note || "This interface previews faculty workflows in-session only; changes are not permanently saved to the server or localStorage."}
        <div className="text-muted" style={{ marginTop: 4, fontSize: 12 }}>
          Required API contract:{" "}
          {endpoints.map((ep, i) => (
            <React.Fragment key={ep}>
              {i > 0 && " · "}
              <code>{ep}</code>
            </React.Fragment>
          ))}
        </div>
      </div>
    </div>
  );
}

export function InlineFeedback({
  error,
  success,
  onClearError,
  onClearSuccess,
}: {
  error?: string;
  success?: string;
  onClearError?: () => void;
  onClearSuccess?: () => void;
}) {
  return (
    <>
      {error ? (
        <div className="alert alert-err" role="alert" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10 }}>
          <span className="row" style={{ gap: 6 }}>
            <AlertCircle size={15} /> {error}
          </span>
          {onClearError && (
            <button type="button" className="btn btn-sm" onClick={onClearError}>Dismiss</button>
          )}
        </div>
      ) : null}
      {success ? (
        <div className="alert alert-ok" role="status" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10 }}>
          <span>{success}</span>
          {onClearSuccess && (
            <button type="button" className="btn btn-sm" onClick={onClearSuccess}>Dismiss</button>
          )}
        </div>
      ) : null}
    </>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div style={{ textAlign: "center", padding: "32px 16px" }}>
      <Inbox size={26} style={{ color: "var(--color-text-muted)", marginBottom: 8 }} />
      <div style={{ fontWeight: 600, fontSize: 14, marginBottom: 4 }}>{title}</div>
      <p className="text-muted" style={{ margin: "0 auto 12px", maxWidth: 420, fontSize: 13 }}>{description}</p>
      {action}
    </div>
  );
}

export function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel = "Confirm",
  busy,
  onCancel,
  onConfirm,
}: {
  open: boolean;
  title: string;
  message: string;
  confirmLabel?: string;
  busy?: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  return (
    <Modal open={open} title={title} onClose={onCancel}>
      <p style={{ marginTop: 0, fontSize: 13.5, lineHeight: 1.5 }}>{message}</p>
      <div className="row" style={{ justifyContent: "flex-end", gap: 8, marginTop: 16 }}>
        <button type="button" className="btn" onClick={onCancel} disabled={busy}>Cancel</button>
        <button type="button" className="btn btn-primary" onClick={onConfirm} disabled={busy}>
          {busy ? "Processing..." : confirmLabel}
        </button>
      </div>
    </Modal>
  );
}

export function ExportButtons({
  onCsv,
  onPrint,
}: {
  onCsv?: () => void;
  onPrint?: () => void;
}) {
  return (
    <div className="row" style={{ gap: 8 }}>
      {onCsv && (
        <button type="button" className="btn btn-sm btn-outline" onClick={onCsv}>
          <Download size={13} /> Export CSV
        </button>
      )}
      {onPrint && (
        <button type="button" className="btn btn-sm btn-outline" onClick={onPrint}>
          <Printer size={13} /> Print / PDF
        </button>
      )}
    </div>
  );
}
