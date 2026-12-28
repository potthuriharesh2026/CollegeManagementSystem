"use client";

import React, { useEffect, useState } from "react";
import { Bell, Lock, Save, Settings, User } from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { SectionCard } from "@/components/ui/Primitives";
import { FacultyRecord, InlineFeedback, PageHeader, str } from "@/app/(dashboards)/faculty/components/FacultyShared";

const PREF_LABELS: [string, string][] = [
  ["notifications_enabled", "Enable all in-app notifications"],
  ["academic_alerts", "Academic announcements"],
  ["exam_alerts", "Examination & hall ticket updates"],
  ["attendance_alerts", "Attendance shortage alerts"],
  ["assignment_alerts", "Assignment deadlines & grades"],
  ["fee_alerts", "Fee due reminders & receipts"],
  ["transport_alerts", "Transport route notifications"],
  ["hostel_alerts", "Hostel notices & outpass updates"],
  ["library_alerts", "Library due dates & reservations"],
  ["certificate_alerts", "Certificate status updates"],
  ["email_channel", "Deliver copy to institutional email"],
];

export default function StudentSettings({
  data,
  onUpdated,
  navigate,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
  navigate: (mod: string) => void;
}) {
  const initialPrefs = (data.preferences || {}) as Record<string, unknown>;
  const [section, setSection] = useState<"account" | "notifications" | "display" | "security">("account");
  const [prefs, setPrefs] = useState<Record<string, boolean>>({});
  const [language, setLanguage] = useState(str(initialPrefs.language, "English (India)"));
  const [dateFormat, setDateFormat] = useState(str(initialPrefs.date_format, "YYYY-MM-DD"));
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  useEffect(() => {
    const next: Record<string, boolean> = {};
    PREF_LABELS.forEach(([k]) => { next[k] = Boolean(initialPrefs[k] ?? true); });
    setPrefs(next);
    setLanguage(str(initialPrefs.language, "English (India)"));
    setDateFormat(str(initialPrefs.date_format, "YYYY-MM-DD"));
  }, [data]);

  async function savePrefs() {
    setBusy(true);
    setErr("");
    try {
      const res = await boltFetch<FacultyRecord>("/api/student/settings", {
        method: "PATCH",
        body: JSON.stringify({ ...prefs, language, date_format: dateFormat }),
      });
      if (res.ok === false || res.error) setErr(str(res.error, "Could not save settings."));
      else {
        setOk("Preferences saved.");
        onUpdated("Account settings saved.");
      }
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Network error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader title="Settings" subtitle="Manage notification preferences, display format, and account shortcuts" />
      <InlineFeedback error={err} success={ok} onClearError={() => setErr("")} onClearSuccess={() => setOk("")} />

      <div style={{ display: "grid", gridTemplateColumns: "220px 1fr", gap: 16, alignItems: "start" }}>
        <div className="card" style={{ padding: 10 }}>
          <div className="stack" style={{ gap: 4 }}>
            {[
              { id: "account", label: "Account Information", icon: <User size={14} /> },
              { id: "notifications", label: "Notifications", icon: <Bell size={14} /> },
              { id: "display", label: "Display Preferences", icon: <Settings size={14} /> },
              { id: "security", label: "Security & Help", icon: <Lock size={14} /> },
            ].map((item) => (
              <button
                key={item.id}
                type="button"
                className={`btn btn-sm ${section === item.id ? "btn-primary" : "btn-ghost"}`}
                style={{ justifyContent: "flex-start" }}
                onClick={() => setSection(item.id as typeof section)}
              >
                {item.icon} {item.label}
              </button>
            ))}
          </div>
        </div>

        <div>
          {section === "account" && (
            <SectionCard title="Account Information" subtitle="Official identity details (read-only)">
              <div className="kv-grid">
                <div><div className="kv-key">Full Name</div><div className="kv-val">{str(data.name)}</div></div>
                <div><div className="kv-key">Roll Number</div><div className="kv-val tabular">{str(data.roll_no)}</div></div>
                <div><div className="kv-key">Email</div><div className="kv-val">{str(data.email)}</div></div>
                <div><div className="kv-key">Role</div><div className="kv-val">{str(data.role, "student")}</div></div>
                <div><div className="kv-key">Course / Branch</div><div className="kv-val">{str(data.course)} · {str(data.branch)}</div></div>
                <div><div className="kv-key">Current Semester</div><div className="kv-val">Semester {str(data.semester)}</div></div>
              </div>
              <div className="row" style={{ gap: 8, marginTop: 14 }}>
                <button type="button" className="btn btn-sm btn-outline" onClick={() => navigate("My Profile")}>Go to My Profile</button>
              </div>
            </SectionCard>
          )}

          {section === "notifications" && (
            <SectionCard
              title="Notification Preferences"
              subtitle="Choose which institutional alerts you want to receive"
              action={<button type="button" className="btn btn-sm btn-primary" disabled={busy} onClick={savePrefs}><Save size={13} /> Save Preferences</button>}
            >
              <div className="stack" style={{ gap: 10 }}>
                {PREF_LABELS.map(([key, label]) => (
                  <label key={key} className="row" style={{ justifyContent: "space-between", fontSize: 13.5, padding: "4px 0" }}>
                    <span>{label}</span>
                    <input
                      type="checkbox"
                      checked={Boolean(prefs[key])}
                      onChange={(e) => setPrefs((p) => ({ ...p, [key]: e.target.checked }))}
                    />
                  </label>
                ))}
              </div>
            </SectionCard>
          )}

          {section === "display" && (
            <SectionCard
              title="Display Preferences"
              subtitle="Preferred language and date formatting"
              action={<button type="button" className="btn btn-sm btn-primary" disabled={busy} onClick={savePrefs}><Save size={13} /> Save Preferences</button>}
            >
              <div className="stack" style={{ gap: 12, maxWidth: 360 }}>
                <div className="field">
                  <label htmlFor="st-lang">Language</label>
                  <select id="st-lang" value={language} onChange={(e) => setLanguage(e.target.value)}>
                    <option>English (India)</option>
                    <option>English (US)</option>
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="st-df">Date Format</label>
                  <select id="st-df" value={dateFormat} onChange={(e) => setDateFormat(e.target.value)}>
                    <option>YYYY-MM-DD</option>
                    <option>DD-MM-YYYY</option>
                    <option>DD MMM YYYY</option>
                  </select>
                </div>
              </div>
            </SectionCard>
          )}

          {section === "security" && (
            <SectionCard title="Security & Support" subtitle="Use the existing account menu for password reset & logout">
              <p className="text-muted" style={{ marginTop: 0, fontSize: 13 }}>
                To change your password or sign out securely, open the top-right user menu and click <strong>Reset Password</strong> or <strong>Logout</strong>.
              </p>
              <button type="button" className="btn btn-sm btn-outline" onClick={() => navigate("Requests and Complaints")}>
                Open Requests & Support
              </button>
            </SectionCard>
          )}
        </div>
      </div>
    </div>
  );
}
