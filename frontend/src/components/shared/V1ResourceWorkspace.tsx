"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { KeyRound, Plus, RefreshCw, Search, ShieldCheck, Trash2 } from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { KpiCard, Modal, StatusBadge, prettyKey, renderValue } from "@/components/ui/Primitives";

export interface V1FieldSpec {
  name: string;
  label: string;
  type?: "text" | "number" | "date" | "datetime-local" | "select" | "boolean" | "json";
  options?: { label: string; value: string }[] | string[];
  required?: boolean;
  defaultValue?: string | number | boolean;
  placeholder?: string;
}

export interface V1RowActionSpec {
  label: string;
  method: "POST" | "PATCH" | "PUT" | "DELETE";
  /** Supports `{id}` and `{row.<field>}` placeholders. */
  endpoint: string;
  body?: Record<string, unknown>;
  fields?: V1FieldSpec[];
  tone?: "primary" | "danger" | "default";
}

export interface V1TabSpec {
  id: string;
  label: string;
  listEndpoint: string;
  createEndpoint?: string;
  createMethod?: "POST" | "PUT";
  createLabel?: string;
  createFields?: V1FieldSpec[];
  columns?: string[];
  rowActions?: V1RowActionSpec[];
}

export interface V1ModuleSpec {
  title: string;
  subtitle: string;
  includeSecurityPanel?: boolean;
  tabs: V1TabSpec[];
}

function interpolateEndpoint(template: string, row: Record<string, unknown>): string {
  return template.replace(/\{([^}]+)\}/g, (_m, key: string) => {
    const clean = key.startsWith("row.") ? key.slice(4) : key;
    return encodeURIComponent(String(row[clean] ?? row.id ?? ""));
  });
}

function extractRows(res: unknown): Record<string, unknown>[] {
  if (Array.isArray(res)) return res as Record<string, unknown>[];
  if (res && typeof res === "object") {
    const obj = res as Record<string, unknown>;
    if (Array.isArray(obj.items)) return obj.items as Record<string, unknown>[];
    if (Array.isArray(obj.results)) return obj.results as Record<string, unknown>[];
    if (Array.isArray(obj.data)) return obj.data as Record<string, unknown>[];
    const firstArr = Object.values(obj).find((v) => Array.isArray(v));
    if (Array.isArray(firstArr)) return firstArr as Record<string, unknown>[];
    return [obj];
  }
  return [];
}

function coerceFieldValue(field: V1FieldSpec, raw: string | boolean): unknown {
  if (field.type === "boolean") return Boolean(raw);
  const str = String(raw ?? "").trim();
  if (field.type === "number") return str === "" ? undefined : Number(str);
  if (field.type === "json") {
    if (!str) return [];
    try {
      return JSON.parse(str);
    } catch {
      return str.split(",").map((s) => s.trim()).filter(Boolean);
    }
  }
  return str === "" ? undefined : str;
}

function AccountSecurityPanel({ onNotify }: { onNotify: (msg: string) => void }) {
  const [sessions, setSessions] = useState<Record<string, unknown>[]>([]);
  const [me, setMe] = useState<Record<string, unknown> | null>(null);
  const [mfaSetup, setMfaSetup] = useState<{ secret?: string; provisioning_uri?: string; recovery_codes?: string[] } | null>(null);
  const [totpCode, setTotpCode] = useState("");
  const [disablePw, setDisablePw] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const loadSec = useCallback(async () => {
    setErr("");
    try {
      const [meRes, sessRes] = await Promise.all([
        boltFetch<Record<string, unknown>>("/api/v1/auth/me"),
        boltFetch<unknown>("/api/v1/auth/sessions"),
      ]);
      setMe(meRes);
      setSessions(extractRows(sessRes));
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to load security details.");
    }
  }, []);

  useEffect(() => {
    loadSec();
  }, [loadSec]);

  async function startMfa() {
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<{ secret?: string; provisioning_uri?: string; recovery_codes?: string[] }>(
        "/api/v1/auth/mfa/setup",
        { method: "POST", body: JSON.stringify({}) }
      );
      setMfaSetup(res);
      onNotify("MFA secret generated. Verify with your authenticator app.");
    } catch (e) {
      setErr(e instanceof Error ? e.message : "MFA setup failed.");
    } finally {
      setBusy(false);
    }
  }

  async function verifyMfa(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      await boltFetch("/api/v1/auth/mfa/verify", {
        method: "POST",
        body: JSON.stringify({ totp_code: totpCode }),
      });
      setTotpCode("");
      setMfaSetup(null);
      onNotify("Two-factor authentication enabled.");
      await loadSec();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "MFA verification failed.");
    } finally {
      setBusy(false);
    }
  }

  async function disableMfa(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      await boltFetch("/api/v1/auth/mfa/disable", {
        method: "POST",
        body: JSON.stringify({ password: disablePw }),
      });
      setDisablePw("");
      onNotify("MFA disabled.");
      await loadSec();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to disable MFA.");
    } finally {
      setBusy(false);
    }
  }

  async function logoutAllSessions() {
    setBusy(true);
    setErr("");
    try {
      await boltFetch("/api/v1/auth/logout-all", { method: "POST", body: JSON.stringify({}) });
      onNotify("All active refresh sessions revoked.");
      await loadSec();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to logout all sessions.");
    } finally {
      setBusy(false);
    }
  }

  async function revokeSession(sessionId: string) {
    try {
      await boltFetch(`/api/v1/auth/sessions/${encodeURIComponent(sessionId)}`, { method: "DELETE" });
      onNotify("Session revoked.");
      await loadSec();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to revoke session.");
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      {err && <div className="alert alert-err">{err}</div>}
      <div className="card">
        <div className="row" style={{ marginBottom: 12 }}>
          <div>
            <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <ShieldCheck size={16} /> Two-Factor Authentication & Auth Profile
            </h3>
            <p className="text-muted" style={{ margin: "2px 0 0", fontSize: 12.5 }}>
              Live `/api/v1/auth/me` and `/api/v1/auth/mfa/*` controls
            </p>
          </div>
          {me ? <StatusBadge value={me.mfa_enabled ? "Active" : "Disabled"} /> : null}
        </div>
        <div className="row" style={{ gap: 10, flexWrap: "wrap" }}>
          <button type="button" className="btn btn-primary" disabled={busy} onClick={startMfa}>
            <KeyRound size={14} /> Generate MFA Setup
          </button>
          <button type="button" className="btn" onClick={loadSec}>
            <RefreshCw size={14} /> Refresh Security State
          </button>
          <button type="button" className="btn" disabled={busy} onClick={logoutAllSessions}>
            Revoke All Sessions
          </button>
        </div>
        {mfaSetup && (
          <form onSubmit={verifyMfa} className="stack" style={{ marginTop: 14, paddingTop: 14, borderTop: "1px solid var(--color-border)" }}>
            <div style={{ fontSize: 12.5 }}>
              <strong>TOTP Secret:</strong> <code>{mfaSetup.secret || "Generated"}</code>
            </div>
            {mfaSetup.recovery_codes && (
              <div style={{ fontSize: 12 }}>
                <strong>Recovery Codes:</strong> <code>{mfaSetup.recovery_codes.join(", ")}</code>
              </div>
            )}
            <div className="row" style={{ gap: 8 }}>
              <input
                type="text"
                placeholder="Enter 6-digit TOTP code"
                value={totpCode}
                onChange={(e) => setTotpCode(e.target.value)}
                required
                style={{ maxWidth: 220 }}
              />
              <button type="submit" className="btn btn-primary" disabled={busy}>
                Verify & Enable MFA
              </button>
            </div>
          </form>
        )}
        {Boolean(me?.mfa_enabled) && (
          <form onSubmit={disableMfa} className="row" style={{ marginTop: 12, gap: 8 }}>
            <input
              type="password"
              placeholder="Current password to disable MFA"
              value={disablePw}
              onChange={(e) => setDisablePw(e.target.value)}
              required
              style={{ maxWidth: 260 }}
            />
            <button type="submit" className="btn" disabled={busy}>
              Disable MFA
            </button>
          </form>
        )}
      </div>

      <div className="card">
        <div className="row" style={{ marginBottom: 10 }}>
          <h3 className="card-title">Active Refresh Sessions ({sessions.length})</h3>
        </div>
        {sessions.length === 0 ? (
          <p className="text-muted" style={{ margin: 0 }}>No active sessions returned.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Session ID</th>
                  <th>IP Address</th>
                  <th>Expires</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {sessions.map((s, idx) => (
                  <tr key={String(s.id ?? idx)}>
                    <td className="tabular">{String(s.id || "—")}</td>
                    <td>{String(s.ip_address || "—")}</td>
                    <td className="tabular">{String(s.expires_at || "—")}</td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() => revokeSession(String(s.id))}
                      >
                        <Trash2 size={13} /> Revoke
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

export default function V1ResourceWorkspace({
  spec,
  search,
  onUpdated,
}: {
  spec: V1ModuleSpec;
  search: string;
  onUpdated: (msg: string) => void;
}) {
  const [tabId, setTabId] = useState(spec.tabs[0]?.id || "");
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [formVals, setFormVals] = useState<Record<string, string | boolean>>({});
  const [actionModal, setActionModal] = useState<{
    action: V1RowActionSpec;
    row: Record<string, unknown>;
  } | null>(null);
  const [actionVals, setActionVals] = useState<Record<string, string | boolean>>({});
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setTabId(spec.tabs[0]?.id || "");
    setErr("");
    setCreateOpen(false);
  }, [spec]);

  const activeTab = useMemo(
    () => spec.tabs.find((t) => t.id === tabId) || spec.tabs[0],
    [spec, tabId]
  );

  const loadRows = useCallback(async () => {
    if (!activeTab) return;
    setLoading(true);
    setErr("");
    try {
      const res = await boltFetch<unknown>(activeTab.listEndpoint);
      setRows(extractRows(res));
    } catch (e) {
      setRows([]);
      setErr(e instanceof Error ? e.message : "Failed to load module data.");
    } finally {
      setLoading(false);
    }
  }, [activeTab]);

  useEffect(() => {
    loadRows();
  }, [loadRows]);

  function openCreateModal() {
    const init: Record<string, string | boolean> = {};
    for (const f of activeTab?.createFields || []) {
      init[f.name] = f.defaultValue !== undefined ? (typeof f.defaultValue === "boolean" ? f.defaultValue : String(f.defaultValue)) : f.type === "boolean" ? true : "";
    }
    setFormVals(init);
    setCreateOpen(true);
  }

  async function submitCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!activeTab?.createEndpoint) return;
    setBusy(true);
    setErr("");
    try {
      const payload: Record<string, unknown> = {};
      for (const f of activeTab.createFields || []) {
        const val = coerceFieldValue(f, formVals[f.name] ?? "");
        if (val !== undefined) payload[f.name] = val;
      }
      await boltFetch(activeTab.createEndpoint, {
        method: activeTab.createMethod || "POST",
        body: JSON.stringify(payload),
      });
      setCreateOpen(false);
      onUpdated(`${activeTab.label} saved cleanly.`);
      await loadRows();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Action failed.");
    } finally {
      setBusy(false);
    }
  }

  async function triggerRowAction(action: V1RowActionSpec, row: Record<string, unknown>) {
    if (action.fields && action.fields.length > 0) {
      const init: Record<string, string | boolean> = {};
      for (const f of action.fields) {
        init[f.name] = f.defaultValue !== undefined ? (typeof f.defaultValue === "boolean" ? f.defaultValue : String(f.defaultValue)) : "";
      }
      setActionVals(init);
      setActionModal({ action, row });
      return;
    }
    setBusy(true);
    setErr("");
    try {
      const url = interpolateEndpoint(action.endpoint, row);
      await boltFetch(url, {
        method: action.method,
        ...(action.method !== "DELETE" ? { body: JSON.stringify(action.body || {}) } : {}),
      });
      onUpdated(`${action.label} completed.`);
      await loadRows();
    } catch (e) {
      setErr(e instanceof Error ? e.message : `${action.label} failed.`);
    } finally {
      setBusy(false);
    }
  }

  async function submitActionModal(e: React.FormEvent) {
    e.preventDefault();
    if (!actionModal) return;
    setBusy(true);
    setErr("");
    try {
      const payload: Record<string, unknown> = { ...(actionModal.action.body || {}) };
      for (const f of actionModal.action.fields || []) {
        const val = coerceFieldValue(f, actionVals[f.name] ?? "");
        if (val !== undefined) payload[f.name] = val;
      }
      const url = interpolateEndpoint(actionModal.action.endpoint, actionModal.row);
      await boltFetch(url, {
        method: actionModal.action.method,
        body: JSON.stringify(payload),
      });
      const label = actionModal.action.label;
      setActionModal(null);
      onUpdated(`${label} completed.`);
      await loadRows();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Action failed.");
    } finally {
      setBusy(false);
    }
  }

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return rows;
    return rows.filter((r) => JSON.stringify(r).toLowerCase().includes(q));
  }, [rows, search]);

  const cols = useMemo(() => {
    if (activeTab?.columns && activeTab.columns.length > 0) return activeTab.columns;
    const first = filtered[0] || rows[0];
    if (!first) return ["id", "status"];
    return Object.keys(first)
      .filter((k) => !["institution_id", "updated_at", "metadata"].includes(k))
      .slice(0, 7);
  }, [activeTab, filtered, rows]);

  return (
    <div className="stack" style={{ gap: 16 }}>
      <div className="cms-page-head">
        <div>
          <h1 className="page-title">{spec.title}</h1>
          <p className="text-muted" style={{ margin: "2px 0 0" }}>{spec.subtitle}</p>
        </div>
        <span className="badge">Live /api/v1 Module</span>
      </div>

      {spec.includeSecurityPanel && <AccountSecurityPanel onNotify={onUpdated} />}

      <div className="kpi-grid">
        <KpiCard label="Active Resource" value={activeTab?.label || "—"} sub={activeTab?.listEndpoint} />
        <KpiCard label="Loaded Records" value={rows.length} sub={`${filtered.length} matching filter`} />
        <KpiCard label="Available Endpoints" value={spec.tabs.length} sub="Live REST endpoints" />
      </div>

      <div className="tabs" role="tablist" style={{ flexWrap: "wrap" }}>
        {spec.tabs.map((t) => (
          <button
            key={t.id}
            type="button"
            className={`tab ${t.id === activeTab?.id ? "active" : ""}`}
            onClick={() => setTabId(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>

      {err && <div className="alert alert-err">{err}</div>}

      <div className="card">
        <div className="row" style={{ marginBottom: 14, flexWrap: "wrap", gap: 10 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <h3 className="card-title">{activeTab?.label}</h3>
            <span className="badge tabular">{filtered.length}</span>
          </div>
          <div className="row" style={{ gap: 8 }}>
            <button type="button" className="btn btn-sm" onClick={loadRows} disabled={loading}>
              <RefreshCw size={13} /> Refresh
            </button>
            {activeTab?.createEndpoint && (
              <button type="button" className="btn btn-sm btn-primary" onClick={openCreateModal}>
                <Plus size={14} /> {activeTab.createLabel || "Create Record"}
              </button>
            )}
          </div>
        </div>

        {loading ? (
          <div className="text-muted" style={{ display: "flex", alignItems: "center", gap: 8, padding: "12px 0" }}>
            <Search size={14} /> Loading live data from {activeTab?.listEndpoint}...
          </div>
        ) : filtered.length === 0 ? (
          <p className="text-muted" style={{ margin: 0 }}>
            No records returned for {activeTab?.label}.
          </p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  {cols.map((c) => (
                    <th key={c}>{prettyKey(c)}</th>
                  ))}
                  {activeTab?.rowActions && activeTab.rowActions.length > 0 && <th>Actions</th>}
                </tr>
              </thead>
              <tbody>
                {filtered.map((row, rIdx) => (
                  <tr key={String(row.id ?? row.code ?? rIdx)}>
                    {cols.map((c) => (
                      <td key={c}>{renderValue(c, row[c])}</td>
                    ))}
                    {activeTab?.rowActions && activeTab.rowActions.length > 0 && (
                      <td>
                        <div className="row" style={{ gap: 6, flexWrap: "wrap" }}>
                          {activeTab.rowActions.map((act) => (
                            <button
                              key={act.label}
                              type="button"
                              disabled={busy}
                              className={`btn btn-sm ${act.tone === "primary" ? "btn-primary" : ""}`}
                              onClick={() => triggerRowAction(act, row)}
                            >
                              {act.label}
                            </button>
                          ))}
                        </div>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Modal open={createOpen} title={activeTab?.createLabel || `New ${activeTab?.label || "Record"}`} onClose={() => setCreateOpen(false)}>
        <form onSubmit={submitCreate} className="stack">
          {(activeTab?.createFields || []).map((f) => (
            <div className="field" key={f.name}>
              <label>{f.label}{f.required ? " *" : ""}</label>
              {f.type === "select" ? (
                <select
                  value={String(formVals[f.name] ?? "")}
                  onChange={(e) => setFormVals({ ...formVals, [f.name]: e.target.value })}
                  required={f.required}
                >
                  <option value="">Select...</option>
                  {(f.options || []).map((opt) => {
                    const val = typeof opt === "string" ? opt : opt.value;
                    const lbl = typeof opt === "string" ? opt : opt.label;
                    return <option key={val} value={val}>{lbl}</option>;
                  })}
                </select>
              ) : f.type === "boolean" ? (
                <label style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <input
                    type="checkbox"
                    checked={Boolean(formVals[f.name])}
                    onChange={(e) => setFormVals({ ...formVals, [f.name]: e.target.checked })}
                  />
                  <span>Enabled</span>
                </label>
              ) : (
                <input
                  type={f.type === "number" ? "number" : f.type === "date" ? "date" : f.type === "datetime-local" ? "datetime-local" : "text"}
                  step={f.type === "number" ? "any" : undefined}
                  placeholder={f.placeholder}
                  value={String(formVals[f.name] ?? "")}
                  onChange={(e) => setFormVals({ ...formVals, [f.name]: e.target.value })}
                  required={f.required}
                />
              )}
            </div>
          ))}
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setCreateOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>
              {busy ? "Saving..." : "Submit"}
            </button>
          </div>
        </form>
      </Modal>

      <Modal open={Boolean(actionModal)} title={actionModal?.action.label || "Action"} onClose={() => setActionModal(null)}>
        <form onSubmit={submitActionModal} className="stack">
          {(actionModal?.action.fields || []).map((f) => (
            <div className="field" key={f.name}>
              <label>{f.label}{f.required ? " *" : ""}</label>
              {f.type === "select" ? (
                <select
                  value={String(actionVals[f.name] ?? "")}
                  onChange={(e) => setActionVals({ ...actionVals, [f.name]: e.target.value })}
                  required={f.required}
                >
                  <option value="">Select...</option>
                  {(f.options || []).map((opt) => {
                    const val = typeof opt === "string" ? opt : opt.value;
                    const lbl = typeof opt === "string" ? opt : opt.label;
                    return <option key={val} value={val}>{lbl}</option>;
                  })}
                </select>
              ) : (
                <input
                  type={f.type === "number" ? "number" : f.type === "date" ? "date" : "text"}
                  step={f.type === "number" ? "any" : undefined}
                  placeholder={f.placeholder}
                  value={String(actionVals[f.name] ?? "")}
                  onChange={(e) => setActionVals({ ...actionVals, [f.name]: e.target.value })}
                  required={f.required}
                />
              )}
            </div>
          ))}
          <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
            <button type="button" className="btn" onClick={() => setActionModal(null)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>
              {busy ? "Running..." : "Confirm"}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
