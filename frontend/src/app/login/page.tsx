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
                onClick={() => setInfo(SHOW_DEMO_CREDENTIALS ? "Demo accounts use password demo123. Click Demo Credentials below to select any role." : "Contact the administration office to reset your password.")}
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
