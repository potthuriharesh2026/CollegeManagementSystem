"use client";

import React, { useState } from "react";
import { boltFetch } from "@/services/apiClient";

export interface ActionField {
  name: string;
  label: string;
  type?: "text" | "number" | "date" | "select" | "password";
  defaultValue?: string;
  options?: string[];
  required?: boolean;
}

export interface DashboardAction {
  id: string;
  label: string;
  method: "POST" | "PATCH";
  endpoint: string;
  fields: ActionField[];
  submitLabel?: string;
  /** Show this form only on these modules. Omit to show on every module of the dashboard. */
  modules?: string[];
}

export default function ActionForm({
  action,
  onDone,
}: {
  action: DashboardAction;
  onDone: (msg: string) => void;
}) {
  const initial: Record<string, string> = {};
  for (const f of action.fields) {
    initial[f.name] = f.defaultValue ?? (f.required === false ? "" : (f.options?.[0] ?? ""));
  }
  const [values, setValues] = useState<Record<string, string>>(initial);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    const payload: Record<string, unknown> = {};
    for (const f of action.fields) {
      const raw = (values[f.name] ?? "").trim();
      if (raw === "") {
        if (f.required === false) continue;
        setErr(`${f.label} is required`);
        return;
      }
      if (f.options?.length === 2 && f.options.includes("true") && f.options.includes("false")) {
        payload[f.name] = raw === "true";
      } else if (f.type === "number") {
        const num = Number(raw);
        if (Number.isNaN(num)) {
          setErr(`${f.label} must be a number`);
          return;
        }
        payload[f.name] = num;
      } else {
        payload[f.name] = raw;
      }
    }
    setBusy(true);
    try {
      await boltFetch(action.endpoint, { method: action.method, body: JSON.stringify(payload) });
      onDone(`${action.label} completed`);
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : "Action failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card">
      <h3 className="card-title" style={{ marginBottom: 12 }}>{action.label}</h3>
      {err && <div className="alert alert-err" style={{ marginBottom: 12 }}>{err}</div>}
      <form onSubmit={submit} className="form-grid">
        {action.fields.map((f) => (
          <div key={f.name} className="field">
            <label>
              {f.label}
              {f.required !== false ? <span style={{ color: "var(--color-danger)" }}> *</span> : null}
            </label>
            {f.type === "select" && f.options ? (
              <select value={values[f.name]} onChange={(e) => setValues((p) => ({ ...p, [f.name]: e.target.value }))}>
                {f.required === false && <option value="">No change</option>}
                {f.options.map((opt) => <option key={opt} value={opt}>{opt}</option>)}
              </select>
            ) : (
              <input
                type={f.type || "text"}
                value={values[f.name]}
                placeholder={`Enter ${f.label.toLowerCase()}`}
                required={f.required !== false}
                onChange={(e) => setValues((p) => ({ ...p, [f.name]: e.target.value }))}
              />
            )}
          </div>
        ))}
        <button type="submit" className="btn btn-primary" disabled={busy}>
          {busy ? "Saving..." : (action.submitLabel || "Submit")}
        </button>
      </form>
    </section>
  );
}
