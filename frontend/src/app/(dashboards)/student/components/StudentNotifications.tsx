"use client";

import React, { useMemo, useState } from "react";
import { Bell, CheckCheck, Eye, Search } from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { KpiCard, Modal, SectionCard } from "@/components/ui/Primitives";
import { asArray, EmptyState, FacultyRecord, InlineFeedback, num, PageHeader, str } from "@/app/(dashboards)/faculty/components/FacultyShared";

export default function StudentNotifications({
  data,
  onUpdated,
  navigate,
}: {
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
  navigate: (mod: string) => void;
}) {
  const notifications = asArray(data.notifications);
  const [query, setQuery] = useState("");
  const [view, setView] = useState<"all" | "unread" | "read">("all");
  const [selected, setSelected] = useState<FacultyRecord | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return notifications.filter((n) => {
      if (view === "unread" && n.is_read) return false;
      if (view === "read" && !n.is_read) return false;
      if (!q) return true;
      return [n.title, n.message, n.source].some((v) => str(v, "").toLowerCase().includes(q));
    });
  }, [notifications, query, view]);

  async function markRead(n: FacultyRecord) {
    setSelected(n);
    if (n.is_read) return;
    try {
      await boltFetch(`/api/student/notifications/${str(n.id)}/read`, { method: "POST" });
      onUpdated("Marked notification as read.");
    } catch {
      /* keep detail open */
    }
  }

  async function markAllRead() {
    setBusy(true);
    setErr("");
    try {
      await boltFetch("/api/student/notifications/read-all", { method: "POST" });
      onUpdated("All notifications marked as read.");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Failed to update notifications");
    } finally {
      setBusy(false);
    }
  }

  function guessTarget(n: FacultyRecord): string | null {
    const t = `${str(n.title)} ${str(n.message)}`.toLowerCase();
    if (t.includes("attendance")) return "Attendance Management";
    if (t.includes("assignment")) return "Assignments and Submissions";
    if (t.includes("exam") || t.includes("hall ticket")) return "Examination Management";
    if (t.includes("result") || t.includes("mark")) return "Results and Marks";
    if (t.includes("fee") || t.includes("receipt")) return "Fees and Payments";
    if (t.includes("library") || t.includes("book")) return "Library Management";
    if (t.includes("transport") || t.includes("bus")) return "Transport Management";
    if (t.includes("hostel")) return "Hostel Management";
    if (t.includes("certificate")) return "Certificates and Documents";
    return null;
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      <PageHeader
        title="Notifications"
        subtitle="Centralized inbox for academic updates, alerts, exams, fees, library, and campus notices"
        action={
          <button type="button" className="btn btn-sm btn-outline" disabled={busy || unreadCount === 0} onClick={markAllRead}>
            <CheckCheck size={14} /> Mark All Read
          </button>
        }
      />
      <InlineFeedback error={err} onClearError={() => setErr("")} />

      <div className="kpi-grid">
        <KpiCard label="Total Notifications" value={notifications.length} icon={<Bell size={16} />} />
        <KpiCard label="Unread" value={num(data.unread_count, unreadCount)} tone={unreadCount > 0 ? "danger" : "success"} />
        <KpiCard label="Read" value={notifications.length - unreadCount} />
      </div>

      <SectionCard
        title={`Inbox (${filtered.length})`}
        action={
          <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
            <div className="row" style={{ gap: 4 }}>
              {(["all", "unread", "read"] as const).map((v) => (
                <button key={v} type="button" className={`btn btn-sm ${view === v ? "btn-primary" : "btn-outline"}`} onClick={() => setView(v)}>
                  {v[0].toUpperCase() + v.slice(1)}
                </button>
              ))}
            </div>
            <div className="cms-search-box" style={{ display: "flex", width: 220 }}>
              <Search size={14} />
              <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search title or message..." />
            </div>
          </div>
        }
      >
        {filtered.length === 0 ? <EmptyState title="No notifications found" description="You are all caught up." /> : (
          <div className="stack" style={{ gap: 8 }}>
            {filtered.map((n) => (
              <div
                key={str(n.id)}
                className="list-item"
                style={{
                  alignItems: "flex-start",
                  background: n.is_read ? undefined : "rgba(22, 140, 140, 0.05)",
                }}
              >
                <div>
                  <div className="row" style={{ gap: 8 }}>
                    <Bell size={13} />
                    <strong>{str(n.title)}</strong>
                    {!n.is_read && <span className="pill info">Unread</span>}
                  </div>
                  <p className="text-muted" style={{ margin: "4px 0 0", fontSize: 12.5 }}>{str(n.message)}</p>
                </div>
                <div className="row" style={{ gap: 6 }}>
                  <span className="text-muted tabular" style={{ fontSize: 11.5 }}>{str(n.created_at).slice(0, 10)}</span>
                  <button type="button" className="btn btn-sm" onClick={() => markRead(n)}><Eye size={12} /> Open</button>
                </div>
              </div>
            ))}
          </div>
        )}
      </SectionCard>

      <Modal open={Boolean(selected)} title={selected ? str(selected.title) : "Notification"} onClose={() => setSelected(null)}>
        {selected && (
          <div className="stack" style={{ gap: 12 }}>
            <p style={{ margin: 0, fontSize: 13.5, lineHeight: 1.5 }}>{str(selected.message)}</p>
            <div className="text-muted tabular" style={{ fontSize: 12 }}>
              Source: {str(selected.source, "Institution")} · {str(selected.created_at)}
            </div>
            <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
              {guessTarget(selected) && (
                <button type="button" className="btn btn-sm btn-primary" onClick={() => { const t = guessTarget(selected)!; setSelected(null); navigate(t); }}>
                  Open {guessTarget(selected)}
                </button>
              )}
              <button type="button" className="btn btn-sm" onClick={() => setSelected(null)}>Close</button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
