"use client";

import React, { useMemo, useState } from "react";
import { Calendar as CalendarIcon, Printer, Utensils } from "lucide-react";

interface WeeklyTimetableProps {
  data: Record<string, unknown>;
  subtitle?: string;
}

interface SlotItem {
  day: string;
  period: string;
  subject_code: string;
  subject_name?: string;
  room?: string;
  faculty?: string;
  section?: string;
}

const DAYS = [
  { key: "Mon", label: "Monday" },
  { key: "Tue", label: "Tuesday" },
  { key: "Wed", label: "Wednesday" },
  { key: "Thu", label: "Thursday" },
  { key: "Fri", label: "Friday" },
];

const TIME_ROWS = [
  { key: "08:00", label: "8:00 AM" },
  { key: "09:00", label: "9:00 AM" },
  { key: "10:00", label: "10:00 AM" },
  { key: "11:00", label: "11:00 AM" },
  { key: "12:00", label: "12:00 PM", isBreak: true },
  { key: "13:00", label: "1:00 PM" },
  { key: "14:00", label: "2:00 PM" },
  { key: "15:00", label: "3:00 PM" },
  { key: "16:00", label: "4:00 PM" },
];

const PASTEL_PALETTE: { bg: string; text: string; border: string }[] = [
  { bg: "#9CEAD0", text: "#064E3B", border: "#7ADFC0" }, // Mint (DBMS / CS501)
  { bg: "#95C5FA", text: "#1E3A8A", border: "#79B4F7" }, // Sky Blue (OS / CS502)
  { bg: "#FDE084", text: "#78350F", border: "#F9D05C" }, // Warm Amber (Networks / CS503)
  { bg: "#D5C4F9", text: "#4C1D95", border: "#C0A8F5" }, // Soft Lavender (Cloud / CS5E1)
  { bg: "#89C4F4", text: "#0C4A6E", border: "#68B3F0" }, // Lab Blue (Lab / CS504)
  { bg: "#FAB5BC", text: "#881337", border: "#F598A2" }, // Soft Coral (Sports)
  { bg: "#BAE6FD", text: "#0C4A6E", border: "#93D5FB" }, // Cyan (Library)
  { bg: "#DCE6F5", text: "#1E293B", border: "#C5D5ED" }, // Periwinkle Slate (Counseling / Study Hall)
];

function tileStyleFor(code: string, name: string): { bg: string; text: string; border: string } {
  const c = code.toUpperCase();
  const n = name.toLowerCase();
  if (c === "CS501" || n.includes("math") || n.includes("dbms")) return PASTEL_PALETTE[0];
  if (c === "CS502" || n.includes("operating") || n.includes("physics")) return PASTEL_PALETTE[1];
  if (c === "CS503" || n.includes("network") || n.includes("english")) return PASTEL_PALETTE[2];
  if (c === "CS5E1" || n.includes("cloud") || n.includes("chem")) return PASTEL_PALETTE[3];
  if (c === "CS504" || n.includes("lab") || n.includes("computer")) return PASTEL_PALETTE[4];
  if (c === "SPORTS" || n.includes("sport")) return PASTEL_PALETTE[5];
  if (c === "LIB" || n.includes("library")) return PASTEL_PALETTE[6];
  if (c === "CNS" || c === "STDY" || n.includes("counsel") || n.includes("study")) return PASTEL_PALETTE[7];
  let hash = 0;
  for (let i = 0; i < c.length; i += 1) hash = (hash * 31 + c.charCodeAt(i)) >>> 0;
  return PASTEL_PALETTE[hash % 5];
}

function normalizeDay(raw: string): string {
  const s = (raw || "").trim().slice(0, 3).toLowerCase();
  if (s === "mon") return "Mon";
  if (s === "tue") return "Tue";
  if (s === "wed") return "Wed";
  if (s === "thu") return "Thu";
  if (s === "fri") return "Fri";
  return raw;
}

function rowKeyForPeriod(period: string): string {
  const hour = Number((period || "").split(":")[0]);
  if (Number.isNaN(hour)) return "09:00";
  return `${String(hour).padStart(2, "0")}:00`;
}

export default function WeeklyTimetable({ data, subtitle }: WeeklyTimetableProps) {
  const rawSlots = (Array.isArray(data.timetable) ? data.timetable : []) as SlotItem[];
  const subjects = (Array.isArray(data.subjects) ? data.subjects : []) as Record<string, unknown>[];
  const profile = (data.profile || {}) as Record<string, unknown>;

  const subjectMap = useMemo(() => {
    const m = new Map<string, string>();
    for (const s of subjects) {
      if (s.code && s.name) m.set(String(s.code), String(s.name));
    }
    return m;
  }, [subjects]);

  const sections = useMemo(
    () => Array.from(new Set(rawSlots.map((s) => s.section || "A"))).sort(),
    [rawSlots]
  );
  const [selectedSection, setSelectedSection] = useState<string>(String(profile.section || sections[0] || "A"));
  const [selectedSlot, setSelectedSlot] = useState<SlotItem | null>(null);

  const gridMap = useMemo(() => {
    const m = new Map<string, SlotItem>();
    for (const slot of rawSlots) {
      if ((slot.section || "A") !== selectedSection) continue;
      const d = normalizeDay(slot.day);
      const rk = rowKeyForPeriod(slot.period);
      m.set(`${d}|${rk}`, slot);
    }
    return m;
  }, [rawSlots, selectedSection]);

  return (
    <div className="stack" style={{ gap: 16 }}>
      <div
        style={{
          background: "linear-gradient(180deg, #EAF2FF 0%, #F7FAFF 100%)",
          border: "1px solid #C9DCF9",
          borderRadius: 20,
          padding: 20,
          boxShadow: "0 12px 32px rgba(23, 54, 93, 0.08)",
        }}
      >
        {/* Top Bar matching reference card */}
        <div className="row" style={{ marginBottom: 16, flexWrap: "wrap", gap: 10 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <span
              style={{
                width: 38,
                height: 38,
                borderRadius: 11,
                background: "#FFFFFF",
                border: "1px solid #D7E5FB",
                display: "grid",
                placeItems: "center",
                boxShadow: "0 2px 8px rgba(37, 99, 235, 0.12)",
                color: "#2563EB",
              }}
            >
              <CalendarIcon size={18} />
            </span>
            <div>
              <h1 style={{ margin: 0, fontSize: 20, fontWeight: 700, color: "#0F172A", letterSpacing: "-0.01em" }}>
                Weekly Timetable
              </h1>
              {subtitle && (
                <div style={{ fontSize: 12, color: "#64748B" }}>{subtitle}</div>
              )}
            </div>
          </div>

          <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
            {sections.length > 1 && (
              <select
                value={selectedSection}
                onChange={(e) => setSelectedSection(e.target.value)}
                aria-label="Select section"
                style={{
                  background: "#FFFFFF",
                  border: "1px solid #CBDDF8",
                  borderRadius: 999,
                  padding: "6px 12px",
                  fontSize: 12.5,
                  fontWeight: 600,
                  color: "#1E293B",
                }}
              >
                {sections.map((sec) => (
                  <option key={sec} value={sec}>Section {sec}</option>
                ))}
              </select>
            )}
            <button
              type="button"
              onClick={() => window.print()}
              className="btn btn-sm"
              style={{
                background: "#FFFFFF",
                border: "1px solid #CBDDF8",
                borderRadius: 999,
              }}
            >
              <Printer size={13} /> Print
            </button>
          </div>
        </div>

        {/* Main Weekly Grid */}
        <div
          style={{
            background: "#FFFFFF",
            borderRadius: 14,
            border: "1px solid #DCE7F9",
            overflowX: "auto",
          }}
        >
          <table
            style={{
              width: "100%",
              minWidth: 740,
              borderCollapse: "separate",
              borderSpacing: "8px 6px",
              padding: "8px 10px",
              background: "#FFFFFF",
            }}
          >
            <thead>
              <tr>
                <th
                  style={{
                    width: 92,
                    textAlign: "left",
                    padding: "8px 10px",
                    fontSize: 13,
                    fontWeight: 600,
                    color: "#334155",
                    borderBottom: "1px solid #E2E8F0",
                  }}
                >
                  Time
                </th>
                {DAYS.map((d) => (
                  <th
                    key={d.key}
                    style={{
                      textAlign: "center",
                      padding: "8px 10px",
                      fontSize: 13.5,
                      fontWeight: 700,
                      color: "#1E293B",
                      borderBottom: "1px solid #E2E8F0",
                    }}
                  >
                    {d.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {TIME_ROWS.map((row) => (
                <tr key={row.key}>
                  <td
                    className="tabular"
                    style={{
                      padding: "10px",
                      fontSize: 13,
                      fontWeight: 600,
                      color: "#334155",
                      whiteSpace: "nowrap",
                      verticalAlign: "middle",
                    }}
                  >
                    {row.label}
                  </td>

                  {row.isBreak ? (
                    <td colSpan={5} style={{ padding: "2px 0" }}>
                      <div
                        style={{
                          background: "#EDF2F7",
                          borderRadius: 10,
                          padding: "10px 16px",
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "center",
                          gap: 8,
                          color: "#475569",
                          fontWeight: 600,
                          fontSize: 13.5,
                          border: "1px solid #E2E8F0",
                        }}
                      >
                        <Utensils size={14} color="#64748B" /> Lunch Break
                      </div>
                    </td>
                  ) : (
                    DAYS.map((d) => {
                      const slot = gridMap.get(`${d.key}|${row.key}`);
                      if (!slot) {
                        return (
                          <td key={d.key} style={{ padding: 0 }}>
                            <div
                              style={{
                                minHeight: 54,
                                borderRadius: 10,
                                border: "1px dashed #E2E8F0",
                                background: "#F8FAFC",
                                display: "grid",
                                placeItems: "center",
                                fontSize: 11.5,
                                color: "#94A3B8",
                              }}
                            >
                              Free Slot
                            </div>
                          </td>
                        );
                      }

                      const title = slot.subject_name || subjectMap.get(slot.subject_code) || slot.subject_code;
                      const palette = tileStyleFor(slot.subject_code, title);
                      const isPicked =
                        selectedSlot?.day === slot.day &&
                        selectedSlot?.period === slot.period &&
                        selectedSlot?.subject_code === slot.subject_code;

                      return (
                        <td key={d.key} style={{ padding: 0 }}>
                          <button
                            type="button"
                            onClick={() => setSelectedSlot(isPicked ? null : slot)}
                            title={`${title} (${slot.subject_code}) · ${slot.faculty || "Faculty"}`}
                            style={{
                              width: "100%",
                              minHeight: 54,
                              textAlign: "left",
                              background: palette.bg,
                              color: palette.text,
                              border: isPicked ? "2px solid #17365D" : `1px solid ${palette.border}`,
                              borderRadius: 10,
                              padding: "8px 11px",
                              cursor: "pointer",
                              display: "flex",
                              flexDirection: "column",
                              justifyContent: "center",
                              gap: 2,
                              boxShadow: isPicked ? "0 4px 10px rgba(23, 54, 93, 0.16)" : "none",
                            }}
                          >
                            <span style={{ fontWeight: 700, fontSize: 13, lineHeight: 1.2 }}>{title}</span>
                            <span style={{ fontSize: 11.5, opacity: 0.85, fontWeight: 500 }}>
                              {slot.room || "LH-201"}
                            </span>
                          </button>
                        </td>
                      );
                    })
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Interactive selected slot inspector */}
        {selectedSlot && (
          <div
            style={{
              marginTop: 12,
              background: "#FFFFFF",
              border: "1px solid #C9DCF9",
              borderRadius: 12,
              padding: "10px 14px",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              flexWrap: "wrap",
              gap: 10,
              fontSize: 13,
            }}
          >
            <div>
              <strong>
                {selectedSlot.subject_code} – {selectedSlot.subject_name || subjectMap.get(selectedSlot.subject_code) || selectedSlot.subject_code}
              </strong>
              <span className="text-muted" style={{ marginLeft: 10 }}>
                {selectedSlot.day} · {selectedSlot.period} · {selectedSlot.room} · {selectedSlot.faculty || "Assigned Faculty"} · Sec {selectedSlot.section || "A"}
              </span>
            </div>
            <button type="button" className="btn btn-sm" onClick={() => setSelectedSlot(null)}>
              Close
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
