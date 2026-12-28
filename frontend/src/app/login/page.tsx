"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Eye, EyeOff, GraduationCap, KeyRound, Lock, Mail, ShieldCheck } from "lucide-react";
import { AuthUser, boltFetch, setSession } from "@/services/apiClient";
import { dashboardPathForRole } from "@/config/roles";
import { Modal } from "@/components/ui/Primitives";
import "./login.css";

// Set NEXT_PUBLIC_SHOW_DEMO_CREDENTIALS=false to hide demo logins in shared deployments.
const SHOW_DEMO_CREDENTIALS = process.env.NEXT_PUBLIC_SHOW_DEMO_CREDENTIALS !== "false";

const DEMO_CREDENTIALS = [
  { role: "Student", email: "student@cms.edu", password: "demo123" },
  { role: "Faculty", email: "faculty@cms.edu", password: "demo123" },
  { role: "HOD", email: "hod@cms.edu", password: "demo123" },
  { role: "Academic Admin", email: "academic@cms.edu", password: "demo123" },
  { role: "Principal", email: "principal@cms.edu", password: "demo123" },
  { role: "Parent", email: "parent@cms.edu", password: "demo123" },
  { role: "NAAC / IQAC", email: "naac@cms.edu", password: "demo123" },
  { role: "Library", email: "library@cms.edu", password: "demo123" },
  { role: "Super Admin", email: "admin@cms.edu", password: "demo123" },
  { role: "Non-Teaching Staff", email: "staff@cms.edu", password: "demo123" },
  { role: "Examination Controller", email: "exam@cms.edu", password: "demo123" },
  { role: "Accountant", email: "accountant@cms.edu", password: "demo123" },
];

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  const [showDemos, setShowDemos] = useState(false);
  const [showReset, setShowReset] = useState(false);
  const [resetEmail, setResetEmail] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [resetNewPw, setResetNewPw] = useState("");
  const [resetMsg, setResetMsg] = useState("");
  const [resetErr, setResetErr] = useState("");
  const [resetBusy, setResetBusy] = useState(false);

  async function handleResetRequest(e: React.FormEvent) {
    e.preventDefault();
    setResetBusy(true);
    setResetErr("");
    setResetMsg("");
    try {
      const res = await boltFetch<{ detail?: string; message?: string; dev_token?: string }>(
        "/api/v1/auth/password/reset-request",
        { method: "POST", body: JSON.stringify({ email: resetEmail.trim() }) }
      );
      setResetMsg(res.message || res.detail || "If the email exists, a reset token has been generated.");
    } catch (err) {
      setResetErr(err instanceof Error ? err.message : "Failed to request password reset.");
    } finally {
      setResetBusy(false);
    }
  }

  async function handleResetConfirm(e: React.FormEvent) {
    e.preventDefault();
    setResetBusy(true);
    setResetErr("");
    setResetMsg("");
    try {
      await boltFetch("/api/v1/auth/password/reset-confirm", {
        method: "POST",
        body: JSON.stringify({ token: resetToken.trim(), new_password: resetNewPw }),
      });
      setResetMsg("Password reset succeeded. You may now sign in with your new password.");
      setResetToken("");
      setResetNewPw("");
    } catch (err) {
      setResetErr(err instanceof Error ? err.message : "Failed to confirm password reset.");
    } finally {
      setResetBusy(false);
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setInfo("");
    try {
      const res = await boltFetch<{ ok: boolean; token: string; user: AuthUser }>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ email: email.trim(), password }),
      });
      if (!res.ok) {
        throw new Error("Invalid email or password");
      }
      setSession(res.token, res.user);
      router.push(dashboardPathForRole(res.user.role));
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Invalid credentials or backend offline. Confirm Django-Bolt is running on port 8000."
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-shell">
      <aside className="auth-aside">
        <div className="auth-brand">
          <div className="auth-logo-mark">
            <GraduationCap size={21} />
          </div>
          <div>
            <div className="auth-brand-title">College Management System</div>
            <div className="auth-brand-sub">Enterprise Institutional Administration</div>
          </div>
        </div>

        <div className="auth-aside-body">
          <div className="auth-eyebrow">
            <ShieldCheck size={14} />
            <span>Academic Session 2026–2027</span>
          </div>
          <h2 className="auth-headline">
            Unified academic, examination, finance, and accreditation portal.
          </h2>
          <p className="auth-lead">
            Role-based access controls enforce strict authority boundaries across academics,
            examinations, student welfare, accounts, library circulation, and NAAC quality audits.
          </p>
          <div className="auth-feature-grid">
            <div className="auth-feature-card">
              <div className="auth-feature-val">12</div>
              <div className="auth-feature-lbl">Role Portals</div>
            </div>
            <div className="auth-feature-card">
              <div className="auth-feature-val">21</div>
              <div className="auth-feature-lbl">Core Modules</div>
            </div>
            <div className="auth-feature-card">
              <div className="auth-feature-val">RBAC</div>
              <div className="auth-feature-lbl">Full Audit Trail</div>
            </div>
          </div>
        </div>

        <div className="auth-aside-foot">
          <span>Institutional Single Sign-In</span>
          <span>All actions logged and audited</span>
        </div>
      </aside>

      <main className="auth-main">
        <div className="auth-card">
          <div style={{ marginBottom: 22 }}>
            <h1 className="page-title" style={{ fontSize: 22 }}>Sign in to your account</h1>
            <p className="text-muted" style={{ margin: "4px 0 0" }}>
              Enter your institutional credentials to access your assigned portal.
            </p>
          </div>

          {error && <div className="alert alert-err" style={{ marginBottom: 14 }}>{error}</div>}
          {info && <div className="alert alert-info" style={{ marginBottom: 14 }}>{info}</div>}

          <form onSubmit={handleSubmit} className="stack" style={{ gap: 14 }}>
            <div className="field">
              <label htmlFor="cms-email">Institutional Email</label>
              <div className="auth-input-wrap">
                <Mail size={15} className="auth-input-icon" />
                <input
                  id="cms-email"
                  type="email"
                  autoComplete="email"
                  placeholder="name@cms.edu"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
              </div>
            </div>

            <div className="field">
              <label htmlFor="cms-password">Password</label>
              <div className="auth-input-wrap">
                <Lock size={15} className="auth-input-icon" />
                <input
                  id="cms-password"
                  type={showPw ? "text" : "password"}
                  autoComplete="current-password"
                  placeholder="Enter your password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
                <button
                  type="button"
                  className="auth-eye"
                  onClick={() => setShowPw((v) => !v)}
                  aria-label={showPw ? "Hide password" : "Show password"}
                >
                  {showPw ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            <div className="row" style={{ fontSize: 12.5 }}>
              <span className="text-muted">Role-scoped routing enforced</span>
              <button
                type="button"
                className="btn-ghost"
                style={{ border: "none", padding: 0, cursor: "pointer", fontSize: 12.5, fontWeight: 600, color: "var(--color-accent)" }}
                onClick={() => {
                  setResetEmail(email);
                  setResetErr("");
                  setResetMsg("");
                  setShowReset(true);
                }}
              >
                Forgot password?
              </button>
            </div>

            <button type="submit" className="btn btn-primary" style={{ width: "100%", height: 40 }} disabled={busy}>
              {busy ? "Signing in..." : "Sign In"}
            </button>

            {SHOW_DEMO_CREDENTIALS && (
              <button
                type="button"
                className="btn btn-outline"
                style={{ width: "100%" }}
                onClick={() => setShowDemos(true)}
              >
                <KeyRound size={14} /> Demo Credentials (All 12 Roles)
              </button>
            )}
          </form>
        </div>
      </main>

      <Modal open={showReset} title="Reset Account Password" onClose={() => setShowReset(false)}>
        <div className="stack" style={{ gap: 14 }}>
          {resetErr && <div className="alert alert-err">{resetErr}</div>}
          {resetMsg && <div className="alert alert-ok">{resetMsg}</div>}
          <form onSubmit={handleResetRequest} className="stack">
            <div className="field">
              <label>Account Email</label>
              <input
                type="email"
                value={resetEmail}
                onChange={(e) => setResetEmail(e.target.value)}
                placeholder="name@cms.edu"
                required
              />
            </div>
            <button type="submit" className="btn btn-outline" disabled={resetBusy}>
              {resetBusy ? "Sending..." : "Request Reset Token"}
            </button>
          </form>
          <form onSubmit={handleResetConfirm} className="stack" style={{ paddingTop: 10, borderTop: "1px solid var(--color-border)" }}>
            <div className="field">
              <label>Reset Token</label>
              <input
                type="text"
                value={resetToken}
                onChange={(e) => setResetToken(e.target.value)}
                placeholder="Paste token"
                required
              />
            </div>
            <div className="field">
              <label>New Password</label>
              <input
                type="password"
                value={resetNewPw}
                onChange={(e) => setResetNewPw(e.target.value)}
                minLength={6}
                required
              />
            </div>
            <button type="submit" className="btn btn-primary" disabled={resetBusy}>
              {resetBusy ? "Updating..." : "Confirm Password Reset"}
            </button>
          </form>
        </div>
      </Modal>

      {SHOW_DEMO_CREDENTIALS && (
      <Modal open={showDemos} title="Demo Credentials (All 12 Roles)" onClose={() => setShowDemos(false)}>
        <div className="stack">
          {DEMO_CREDENTIALS.map((c) => (
            <div key={c.email} className="auth-cred-row">
              <strong style={{ color: "var(--color-primary)" }}>{c.role}</strong>
              <code>{c.email}</code>
              <code className="tabular">{c.password}</code>
              <button
                type="button"
                className="btn btn-sm btn-primary"
                onClick={() => {
                  setEmail(c.email);
                  setPassword(c.password);
                  setError("");
                  setInfo(`Loaded ${c.role} credentials. Click Sign In.`);
                  setShowDemos(false);
                }}
              >
                Use
              </button>
            </div>
          ))}
        </div>
      </Modal>
      )}
    </div>
  );
}
