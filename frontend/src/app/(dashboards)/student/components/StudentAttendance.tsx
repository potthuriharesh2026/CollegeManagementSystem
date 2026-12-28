"use client";

import React, { useMemo, useState } from "react";
import {
  AlertTriangle,
  Calendar as CalendarIcon,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Download,
  Eye,
  FilePlus2,
  Filter,
  Info,
  Search,
  ShieldAlert,
  TrendingUp,
} from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { DonutChart, KpiCard, Modal, ProgressBarRow, SectionCard, StatusBadge } from "@/components/ui/Primitives";
import {
  DOC_MIMES,
  MAX_DOC_BYTES,
  MONTH_NAMES,
  WEEKDAYS,
  calcNeeded,
  calcSafeMisses,
  csvCell,
  fileToDataUrl,
  fmtTimestamp,
  isoWeekKey,
  s,
  type SessionRow,
  type SubjectRow,
} from "./attendance/attendanceUtils";
import AttendanceCalculator from "./attendance/AttendanceCalculator";

interface StudentAttendanceProps {
  data: Record<string, unknown>;
  onUpdated: (msg: string) => void;
}

export default function StudentAttendance({ data, onUpdated }: StudentAttendanceProps) {
  const policy = (data.policy || {}) as Record<string, unknown>;
  const minPct = Number(policy.minimum_required_pct ?? 75);
  const condonationMin = Number(policy.condonation_min_pct ?? 65);
  const allowExport = Boolean(policy.allow_csv_export ?? true);
  const allowDoc = Boolean(policy.allow_supporting_document ?? true);

  const summary = (data.summary || {}) as Record<string, unknown>;
  const records = (Array.isArray(data.records) ? data.records : []) as SubjectRow[];
  const sessions = (Array.isArray(data.sessions) ? data.sessions : []) as SessionRow[];
  const calendarData = (data.calendar || {}) as Record<string, unknown>;
  const corrections = (Array.isArray(data.corrections) ? data.corrections : []) as Record<string, unknown>[];
  const leaves = (Array.isArray(data.leaves) ? data.leaves : []) as Record<string, unknown>[];
  const alerts = (Array.isArray(data.alerts) ? data.alerts : []) as Record<string, unknown>[];

  const semesters = useMemo(
    () => Array.from(new Set(records.map((r) => Number(r.semester)))).filter(Boolean).sort((a, b) => a - b),
    [records]
  );

  // 1. Subject-wise table state
  const [subSearch, setSubSearch] = useState("");
  const [subCodeFilter, setSubCodeFilter] = useState("ALL");
  const [subSemFilter, setSubSemFilter] = useState("ALL");
  const [subStatusFilter, setSubStatusFilter] = useState("ALL");
  const [subSort, setSubSort] = useState<{ key: keyof SubjectRow; asc: boolean }>({ key: "subject_code", asc: true });
  const [subPage, setSubPage] = useState(1);
  const [detailSubject, setDetailSubject] = useState<SubjectRow | null>(null);

  const filteredSubjects = useMemo(() => {
    const q = subSearch.trim().toLowerCase();
    const list = records.filter((r) => {
      if (subCodeFilter !== "ALL" && r.subject_code !== subCodeFilter) return false;
      if (subSemFilter !== "ALL" && String(r.semester) !== subSemFilter) return false;
      if (subStatusFilter !== "ALL" && r.status !== subStatusFilter) return false;
      if (q && !`${r.subject_code} ${r.subject_name} ${r.faculty_name} ${r.subject_type}`.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
    return [...list].sort((a, b) => {
      const av = a[subSort.key] ?? "";
      const bv = b[subSort.key] ?? "";
      if (typeof av === "number" && typeof bv === "number") return subSort.asc ? av - bv : bv - av;
      return subSort.asc
        ? String(av).localeCompare(String(bv), undefined, { numeric: true })
        : String(bv).localeCompare(String(av), undefined, { numeric: true });
    });
  }, [records, subSearch, subCodeFilter, subSemFilter, subStatusFilter, subSort]);

  const SUB_PAGE_SIZE = 6;
  const subTotalPages = Math.max(1, Math.ceil(filteredSubjects.length / SUB_PAGE_SIZE));
  const subSlice = filteredSubjects.slice((Math.min(subPage, subTotalPages) - 1) * SUB_PAGE_SIZE, Math.min(subPage, subTotalPages) * SUB_PAGE_SIZE);

  // 2. Interactive Analytics filters
  const [anFrom, setAnFrom] = useState("");
  const [anTo, setAnTo] = useState("");
  const [anSem, setAnSem] = useState("ALL");
  const [anSubj, setAnSubj] = useState("ALL");

  const analyticsCalc = useMemo(() => {
    const scoped = sessions.filter((x) => {
      if (anSem !== "ALL" && String(x.semester) !== anSem) return false;
      if (anSubj !== "ALL" && x.subject_code !== anSubj) return false;
      if (anFrom && x.date < anFrom) return false;
      if (anTo && x.date > anTo) return false;
      return true;
    });
    let present = 0;
    let absent = 0;
    let leave = 0;
    let unrecorded = 0;
    let thC = 0;
    let thA = 0;
    let prC = 0;
    let prA = 0;
    const monthMap = new Map<string, { month: string; conducted: number; attended: number; absent: number }>();
    const weekMap = new Map<string, { week: string; conducted: number; attended: number }>();
    const subjMap = new Map<string, { code: string; conducted: number; attended: number }>();

    for (const row of scoped) {
      if (row.status === "Approved Leave") {
        leave += 1;
        continue;
      }
      if (row.status === "Unrecorded") {
        unrecorded += 1;
        continue;
      }
      if (row.status !== "Present" && row.status !== "Absent") continue;

      const isPresent = row.status === "Present";
      if (isPresent) present += 1;
      else absent += 1;

      if (row.session_type === "Practical") {
        prC += 1;
        if (isPresent) prA += 1;
      } else {
        thC += 1;
        if (isPresent) thA += 1;
      }

      const m = row.date.slice(0, 7);
      const mb = monthMap.get(m) || { month: m, conducted: 0, attended: 0, absent: 0 };
      mb.conducted += 1;
      if (isPresent) mb.attended += 1;
      else mb.absent += 1;
      monthMap.set(m, mb);

      const wk = isoWeekKey(row.date);
      const wb = weekMap.get(wk) || { week: wk, conducted: 0, attended: 0 };
      wb.conducted += 1;
      if (isPresent) wb.attended += 1;
      weekMap.set(wk, wb);

      const sb = subjMap.get(row.subject_code) || { code: row.subject_code, conducted: 0, attended: 0 };
      sb.conducted += 1;
      if (isPresent) sb.attended += 1;
      subjMap.set(row.subject_code, sb);
    }

    const monthly = Array.from(monthMap.values())
      .sort((a, b) => a.month.localeCompare(b.month))
      .map((m) => ({ ...m, pct: m.conducted ? Math.round((m.attended / m.conducted) * 1000) / 10 : 0 }));
    const weekly = Array.from(weekMap.values())
      .sort((a, b) => a.week.localeCompare(b.week))
      .slice(-8)
      .map((w) => ({ ...w, pct: w.conducted ? Math.round((w.attended / w.conducted) * 1000) / 10 : 0 }));
    const bySubj = Array.from(subjMap.values())
      .sort((a, b) => a.code.localeCompare(b.code))
      .map((x) => ({ ...x, pct: x.conducted ? Math.round((x.attended / x.conducted) * 1000) / 10 : 0 }));

    const conducted = present + absent;
    return {
      conducted,
      present,
      absent,
      leave,
      unrecorded,
      overallPct: conducted ? Math.round((present / conducted) * 1000) / 10 : 0,
      theoryPct: thC ? Math.round((thA / thC) * 1000) / 10 : null,
      theoryCounts: { a: thA, c: thC },
      practicalPct: prC ? Math.round((prA / prC) * 1000) / 10 : null,
      practicalCounts: { a: prA, c: prC },
      monthly,
      weekly,
      bySubj,
    };
  }, [sessions, anFrom, anTo, anSem, anSubj]);

  // 3. Interactive Calendar state
  const latestSessionDate = useMemo(() => {
    const first = sessions.find((x) => x.date)?.date;
    return first || "2026-12-18";
  }, [sessions]);

  const [calYear, setCalYear] = useState<number>(() => Number(latestSessionDate.slice(0, 4)) || 2026);
  const [calMonth, setCalMonth] = useState<number>(() => (Number(latestSessionDate.slice(5, 7)) || 12) - 1); // 0-indexed
  const [selectedDate, setSelectedDate] = useState<string>(latestSessionDate);

  const calendarIndex = useMemo(() => {
    const sessByDate = new Map<string, SessionRow[]>();
    for (const row of sessions) {
      const list = sessByDate.get(row.date) || [];
      list.push(row);
      sessByDate.set(row.date, list);
    }
    const holidayMap = new Map<string, { title: string; type: string }>();
    const holidays = Array.isArray(calendarData.holidays) ? (calendarData.holidays as Record<string, unknown>[]) : [];
    const nonWorking = Array.isArray(calendarData.non_working_days) ? (calendarData.non_working_days as Record<string, unknown>[]) : [];
    const calEvents = Array.isArray(calendarData.events) ? (calendarData.events as Record<string, unknown>[]) : [];
    for (const h of holidays) holidayMap.set(String(h.date), { title: String(h.title || "Holiday"), type: "Holiday" });
    for (const nw of nonWorking) if (!holidayMap.has(String(nw.date))) holidayMap.set(String(nw.date), { title: String(nw.title || "Non-Working"), type: "Non-Working" });

    const eventMap = new Map<string, string>();
    for (const ev of calEvents) eventMap.set(String(ev.date), String(ev.title || "Academic Event"));

    const pendingCorrDates = new Set<string>(
      corrections
        .filter((c) => ["Submitted", "Under Review", "More Information Required"].includes(String(c.status)))
        .map((c) => String(c.session_date))
    );

    const approvedLeaveRanges = Array.isArray(calendarData.approved_leaves)
      ? (calendarData.approved_leaves as Record<string, unknown>[])
      : [];

    return { sessByDate, holidayMap, eventMap, pendingCorrDates, approvedLeaveRanges };
  }, [sessions, calendarData, corrections]);

  const calendarGrid = useMemo(() => {
    const firstOfMonth = new Date(Date.UTC(calYear, calMonth, 1));
    const daysInMonth = new Date(Date.UTC(calYear, calMonth + 1, 0)).getUTCDate();
    const startOffset = (firstOfMonth.getUTCDay() + 6) % 7; // Mon=0 .. Sun=6
    const cells: { iso: string; day: number; weekdayIdx: number }[] = [];
    for (let i = 0; i < startOffset; i += 1) cells.push({ iso: "", day: 0, weekdayIdx: i });
    for (let d = 1; d <= daysInMonth; d += 1) {
      const iso = `${calYear}-${String(calMonth + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
      const wd = (startOffset + d - 1) % 7;
      cells.push({ iso, day: d, weekdayIdx: wd });
    }
    return cells;
  }, [calYear, calMonth]);

  function stepMonth(delta: number) {
    let m = calMonth + delta;
    let y = calYear;
    if (m < 0) {
      m = 11;
      y -= 1;
    } else if (m > 11) {
      m = 0;
      y += 1;
    }
    setCalMonth(m);
    setCalYear(y);
  }

  function isDateInApprovedLeave(iso: string): boolean {
    return calendarIndex.approvedLeaveRanges.some((lv) => {
      const f = String(lv.from_date || "");
      const t = String(lv.to_date || "");
      return f && t && iso >= f && iso <= t;
    });
  }

  const selectedDaySessions = calendarIndex.sessByDate.get(selectedDate) || [];
  const selectedDayHoliday = calendarIndex.holidayMap.get(selectedDate);
  const selectedDayEvent = calendarIndex.eventMap.get(selectedDate);

  // 4. Attendance History filters & pagination
  const [histFrom, setHistFrom] = useState("");
  const [histTo, setHistTo] = useState("");
  const [histSubj, setHistSubj] = useState("ALL");
  const [histSem, setHistSem] = useState("ALL");
  const [histStatus, setHistStatus] = useState("ALL");
  const [histType, setHistType] = useState("ALL");
  const [histSearch, setHistSearch] = useState("");
  const [histPage, setHistPage] = useState(1);

  const filteredHistory = useMemo(() => {
    const q = histSearch.trim().toLowerCase();
    return sessions.filter((row) => {
      if (histFrom && row.date < histFrom) return false;
      if (histTo && row.date > histTo) return false;
      if (histSubj !== "ALL" && row.subject_code !== histSubj) return false;
      if (histSem !== "ALL" && String(row.semester) !== histSem) return false;
      if (histStatus !== "ALL" && row.status !== histStatus) return false;
      if (histType !== "ALL" && row.session_type !== histType) return false;
      if (q && !`${row.date} ${row.day} ${row.subject_code} ${row.subject_name} ${row.faculty_name} ${row.period} ${row.status}`.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
  }, [sessions, histFrom, histTo, histSubj, histSem, histStatus, histType, histSearch]);

  const HIST_PAGE_SIZE = 10;
  const histTotalPages = Math.max(1, Math.ceil(filteredHistory.length / HIST_PAGE_SIZE));
  const histSlice = filteredHistory.slice((Math.min(histPage, histTotalPages) - 1) * HIST_PAGE_SIZE, Math.min(histPage, histTotalPages) * HIST_PAGE_SIZE);

  function exportHistoryCsv() {
    if (!allowExport) return;
    const headers = ["Date", "Day", "Subject Code", "Subject Name", "Faculty", "Period", "Type", "Room", "Status", "Recorded At"];
    const lines = [
      headers.join(","),
      ...filteredHistory.map((r) =>
        [r.date, r.day, r.subject_code, r.subject_name, r.faculty_name, r.period, r.session_type, r.room || "", r.status, r.recorded_at || ""]
          .map(csvCell)
          .join(",")
      ),
    ];
    const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `attendance_history_${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  // 6. Correction Request form state
  const [corrSubject, setCorrSubject] = useState<string>(records[0]?.subject_code || "CS503");
  const [corrDate, setCorrDate] = useState<string>("2026-12-21");
  const [corrPeriod, setCorrPeriod] = useState<string>("11:15-12:15");
  const [corrSessionId, setCorrSessionId] = useState<string | null>(null);
  const [corrReqStatus, setCorrReqStatus] = useState<string>("Present");
  const [corrReason, setCorrReason] = useState<string>("");
  const [corrFile, setCorrFile] = useState<File | null>(null);
  const [corrBusy, setCorrBusy] = useState(false);
  const [corrErr, setCorrErr] = useState("");
  const [corrOpen, setCorrOpen] = useState(false);

  const matchedSession = useMemo(
    () =>
      sessions.find(
        (x) =>
          (corrSessionId && x.id === corrSessionId) ||
          (x.subject_code === corrSubject && x.date === corrDate && x.period === corrPeriod)
      ) || null,
    [sessions, corrSessionId, corrSubject, corrDate, corrPeriod]
  );

  function prefillCorrection(row: SessionRow) {
    setCorrErr("");
    setCorrSubject(row.subject_code);
    setCorrDate(row.date);
    setCorrPeriod(row.period);
    setCorrSessionId(row.id);
    setCorrReqStatus("Present");
    setCorrOpen(true);
    document.getElementById("sec-corrections")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  async function submitCorrection(e: React.FormEvent) {
    e.preventDefault();
    setCorrErr("");
    if (corrReason.trim().length < 10) {
      setCorrErr("Please provide at least 10 characters explaining the discrepancy.");
      return;
    }
    let docDataUrl: string | null = null;
    let docName: string | null = null;
    if (corrFile) {
      if (!DOC_MIMES.includes(corrFile.type.toLowerCase())) {
        setCorrErr("Supporting proof must be PDF, PNG, or JPEG.");
        return;
      }
      if (corrFile.size > MAX_DOC_BYTES) {
        setCorrErr("Supporting proof must be 2 MB or smaller.");
        return;
      }
      docDataUrl = await fileToDataUrl(corrFile);
      docName = corrFile.name;
    }
    setCorrBusy(true);
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/attendance/corrections", {
        method: "POST",
        body: JSON.stringify({
          subject_code: corrSubject,
          session_date: corrDate,
          period: corrPeriod,
          requested_status: corrReqStatus,
          reason: corrReason.trim(),
          session_id: corrSessionId,
          document_name: docName,
          document_data_url: docDataUrl,
        }),
      });
      setCorrReason("");
      setCorrFile(null);
      setCorrSessionId(null);
      setCorrOpen(false);
      onUpdated(res.message || "Attendance correction request submitted.");
    } catch (err) {
      setCorrErr(err instanceof Error ? err.message : "Could not submit correction request.");
    } finally {
      setCorrBusy(false);
    }
  }

  // 7. Student-only Leave Application state (inside Attendance Management)
  const [leaveOpen, setLeaveOpen] = useState(false);
  const [leaveFrom, setLeaveFrom] = useState("2026-12-29");
  const [leaveTo, setLeaveTo] = useState("2026-12-30");
  const [leaveReason, setLeaveReason] = useState("");
  const [leaveBusy, setLeaveBusy] = useState(false);
  const [leaveErr, setLeaveErr] = useState("");

  async function submitLeave(e: React.FormEvent) {
    e.preventDefault();
    setLeaveErr("");
    if (leaveReason.trim().length < 5) {
      setLeaveErr("Please enter a leave reason (minimum 5 characters).");
      return;
    }
    if (!leaveFrom || !leaveTo || leaveTo < leaveFrom) {
      setLeaveErr("To Date must be on or after From Date.");
      return;
    }
    setLeaveBusy(true);
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/leaves", {
        method: "POST",
        body: JSON.stringify({
          from_date: leaveFrom,
          to_date: leaveTo,
          reason: leaveReason.trim(),
        }),
      });
      setLeaveReason("");
      setLeaveOpen(false);
      onUpdated(res.message || "Student leave application submitted.");
    } catch (err) {
      setLeaveErr(err instanceof Error ? err.message : "Could not submit leave application.");
    } finally {
      setLeaveBusy(false);
    }
  }

  const overallPct = Number(summary.overall_pct ?? 0);
  const overallStatus = s(summary.overall_status, "Eligible");
  const detailSessions = useMemo(
    () => (detailSubject ? sessions.filter((x) => x.subject_code === detailSubject.subject_code) : []),
    [detailSubject, sessions]
  );

  return (
    <div className="stack" style={{ gap: 18 }}>
      {/* Header */}
      <div className="cms-page-head">
        <div>
          <h1 className="page-title">Attendance Management</h1>
          <p className="text-muted" style={{ margin: "2px 0 0" }}>
            Official faculty-submitted attendance, interactive analytics, academic calendar, eligibility projection & correction workflow
          </p>
        </div>
        <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
          <span className="badge">Policy Threshold: {minPct}%</span>
          <StatusBadge value={overallStatus} />
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={() => {
              setLeaveErr("");
              setLeaveOpen(true);
            }}
          >
            <CalendarIcon size={14} /> Apply for Leave
          </button>
        </div>
      </div>

      {/* 1. Attendance Overview KPIs */}
      <section className="kpi-grid">
        <KpiCard
          label="Overall Attendance"
          value={`${overallPct}%`}
          sub={`Policy minimum: ${minPct}%`}
          tone={overallPct < minPct ? "danger" : "success"}
          badge={<StatusBadge value={overallStatus} />}
          icon={<TrendingUp size={16} />}
        />
        <KpiCard
          label="Classes Conducted"
          value={s(summary.total_conducted, "0")}
          sub={`${s(summary.unrecorded_sessions, "0")} unrecorded scheduled`}
          icon={<CalendarIcon size={16} />}
        />
        <KpiCard
          label="Classes Attended"
          value={s(summary.total_attended, "0")}
          sub="Verified Present sessions"
          tone="success"
          icon={<CheckCircle2 size={16} />}
        />
        <KpiCard
          label="Total Absences"
          value={s(summary.total_absent, "0")}
          sub={`${s(summary.approved_leaves, "0")} approved leave session(s)`}
          tone={Number(summary.total_absent ?? 0) > 0 ? "danger" : "default"}
          icon={<AlertTriangle size={16} />}
        />
        <KpiCard
          label="Below Threshold"
          value={s(summary.below_threshold_subjects, "0")}
          sub={`Subjects under ${minPct}%`}
          tone={Number(summary.below_threshold_subjects ?? 0) > 0 ? "danger" : "success"}
          icon={<ShieldAlert size={16} />}
        />
      </section>

      {/* 3. Shortage Alerts & Policy Notifications */}
      {alerts.length > 0 && (
        <SectionCard
          title={`Attendance Alerts & Policy Notices (${alerts.length})`}
          subtitle={`Evaluated dynamically against institutional policy (${minPct}% mandatory · ${condonationMin}% condonation floor)`}
        >
          <div className="stack" style={{ gap: 8 }}>
            {alerts.map((al) => {
              const sev = s(al.severity, "info");
              const alertClass = sev === "danger" ? "alert alert-err" : sev === "ok" ? "alert alert-ok" : "alert";
              return (
                <div key={s(al.id)} className={alertClass} style={{ justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                    {sev === "danger" ? <ShieldAlert size={16} /> : sev === "ok" ? <CheckCircle2 size={16} /> : <Info size={16} />}
                    <div>
                      <strong style={{ fontSize: 13 }}>{s(al.title)}</strong>
                      <div className="text-muted" style={{ fontSize: 12.5 }}>{s(al.message)}</div>
                    </div>
                  </div>
                  {al.subject_code ? (
                    <button
                      type="button"
                      className="btn btn-sm btn-outline"
                      onClick={() => {
                        const found = records.find((r) => r.subject_code === String(al.subject_code));
                        if (found) setDetailSubject(found);
                      }}
                    >
                      Inspect Subject
                    </button>
                  ) : null}
                </div>
              );
            })}
          </div>
        </SectionCard>
      )}

      {/* 2. Subject-wise Attendance */}
      <SectionCard
        title={`Subject-wise Attendance (${filteredSubjects.length})`}
        subtitle="Subjects from your enrolled semester; click any subject to inspect session history and recovery projection"
      >
        <div className="form-grid" style={{ marginBottom: 14 }}>
          <div className="field">
            <label>Search Subject or Faculty</label>
            <div className="cms-search-box" style={{ display: "flex", width: "100%" }}>
              <Search size={14} />
              <input
                type="search"
                value={subSearch}
                onChange={(e) => { setSubSearch(e.target.value); setSubPage(1); }}
                placeholder="Code, name, faculty..."
              />
            </div>
          </div>
          <div className="field">
            <label>Subject</label>
            <select value={subCodeFilter} onChange={(e) => { setSubCodeFilter(e.target.value); setSubPage(1); }}>
              <option value="ALL">All Enrolled Subjects</option>
              {records.map((r) => (
                <option key={r.subject_code} value={r.subject_code}>{r.subject_code} – {r.subject_name}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>Semester</label>
            <select value={subSemFilter} onChange={(e) => { setSubSemFilter(e.target.value); setSubPage(1); }}>
              <option value="ALL">All Semesters</option>
              {semesters.map((sem) => (
                <option key={sem} value={String(sem)}>Semester {sem}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>Attendance Status</label>
            <select value={subStatusFilter} onChange={(e) => { setSubStatusFilter(e.target.value); setSubPage(1); }}>
              <option value="ALL">All Statuses</option>
              <option value="Eligible">Eligible</option>
              <option value="Condonation Band">Condonation Band</option>
              <option value="Shortage">Shortage</option>
              <option value="No Records">No Records</option>
            </select>
          </div>
        </div>

        {subSlice.length === 0 ? (
          <div className="text-muted" style={{ textAlign: "center", padding: "18px 0" }}>
            No subjects match your current filters.
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  {(
                    [
                      ["subject_code", "Code"],
                      ["subject_name", "Subject Name"],
                      ["subject_type", "Type"],
                      ["faculty_name", "Faculty"],
                      ["conducted", "Conducted"],
                      ["attended", "Attended"],
                      ["absent", "Absences"],
                      ["percentage", "Attendance %"],
                      ["status", "Status"],
                    ] as [keyof SubjectRow, string][]
                  ).map(([key, label]) => (
                    <th key={String(key)}>
                      <button
                        type="button"
                        onClick={() => setSubSort((prev) => (prev.key === key ? { key, asc: !prev.asc } : { key, asc: true }))}
                      >
                        <span>{label}</span>
                      </button>
                    </th>
                  ))}
                  <th style={{ textAlign: "right" }}>Action</th>
                </tr>
              </thead>
              <tbody>
                {subSlice.map((r) => {
                  const pctNum = r.percentage ?? 0;
                  const barColor =
                    r.percentage === null
                      ? "#94A3B8"
                      : pctNum >= minPct
                      ? "var(--color-success)"
                      : pctNum >= condonationMin
                      ? "var(--color-warning)"
                      : "var(--color-danger)";
                  return (
                    <tr key={r.subject_code}>
                      <td><strong>{r.subject_code}</strong></td>
                      <td>
                        <div>{r.subject_name}</div>
                        <div className="text-muted" style={{ fontSize: 11.5 }}>Sem {r.semester} · {r.credits} Cr{r.unrecorded > 0 ? ` · ${r.unrecorded} unrecorded` : ""}</div>
                      </td>
                      <td><span className="badge">{r.subject_type}</span></td>
                      <td>{r.faculty_name}</td>
                      <td className="tabular">{r.conducted}</td>
                      <td className="tabular">{r.attended}</td>
                      <td className="tabular" style={{ color: r.absent > 0 ? "var(--color-danger)" : undefined, fontWeight: r.absent > 0 ? 600 : 400 }}>{r.absent}</td>
                      <td style={{ minWidth: 135 }}>
                        <ProgressBarRow
                          label=""
                          valueLabel={r.percentage === null ? "Pending" : `${r.percentage}%`}
                          percent={r.percentage ?? 0}
                          color={barColor}
                        />
                      </td>
                      <td><StatusBadge value={r.status} /></td>
                      <td style={{ textAlign: "right" }}>
                        <button type="button" className="btn btn-sm btn-outline" onClick={() => setDetailSubject(r)}>
                          <Eye size={13} /> Details
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {subTotalPages > 1 && (
          <div className="row" style={{ marginTop: 12 }}>
            <span className="text-muted tabular" style={{ fontSize: 12 }}>Page {Math.min(subPage, subTotalPages)} of {subTotalPages}</span>
            <div className="row" style={{ gap: 6 }}>
              <button type="button" className="btn btn-sm" disabled={subPage <= 1} onClick={() => setSubPage((p) => p - 1)}>
                <ChevronLeft size={14} /> Prev
              </button>
              <button type="button" className="btn btn-sm" disabled={subPage >= subTotalPages} onClick={() => setSubPage((p) => p + 1)}>
                Next <ChevronRight size={14} />
              </button>
            </div>
          </div>
        )}
      </SectionCard>

      {/* 4. Interactive Attendance Analytics */}
      <SectionCard
        title="Interactive Attendance Analytics"
        subtitle="Filter by date range, semester, or subject — all visualizations refresh directly from session records"
        action={<span className="badge"><Filter size={11} /> {analyticsCalc.conducted} Sessions Evaluated</span>}
      >
        <div className="form-grid" style={{ marginBottom: 16 }}>
          <div className="field">
            <label>From Date</label>
            <input type="date" value={anFrom} onChange={(e) => setAnFrom(e.target.value)} />
          </div>
          <div className="field">
            <label>To Date</label>
            <input type="date" value={anTo} onChange={(e) => setAnTo(e.target.value)} />
          </div>
          <div className="field">
            <label>Semester</label>
            <select value={anSem} onChange={(e) => setAnSem(e.target.value)}>
              <option value="ALL">All Semesters</option>
              {semesters.map((sem) => <option key={sem} value={String(sem)}>Semester {sem}</option>)}
            </select>
          </div>
          <div className="field">
            <label>Subject</label>
            <select value={anSubj} onChange={(e) => setAnSubj(e.target.value)}>
              <option value="ALL">All Subjects</option>
              {records.map((r) => <option key={r.subject_code} value={r.subject_code}>{r.subject_code} – {r.subject_name}</option>)}
            </select>
          </div>
        </div>

        <div className="grid-2" style={{ gap: 16, marginBottom: 16 }}>
          {/* Present vs Absent Donut + Theory vs Practical */}
          <div className="stack" style={{ gap: 12 }}>
            <DonutChart
              percent={analyticsCalc.overallPct}
              color={analyticsCalc.overallPct >= minPct ? "var(--color-primary)" : "var(--color-danger)"}
              label="Present vs Absent Distribution"
              sub={`${analyticsCalc.present} Present · ${analyticsCalc.absent} Absent · ${analyticsCalc.leave} Leave · ${analyticsCalc.unrecorded} Unrecorded`}
            />
            <div className="card" style={{ padding: 14, background: "var(--color-bg)" }}>
              <strong style={{ fontSize: 13, display: "block", marginBottom: 10 }}>Theory vs Practical Comparison</strong>
              <div className="stack" style={{ gap: 10 }}>
                <ProgressBarRow
                  label={`Theory Sessions (${analyticsCalc.theoryCounts.a}/${analyticsCalc.theoryCounts.c})`}
                  valueLabel={analyticsCalc.theoryPct === null ? "No records" : `${analyticsCalc.theoryPct}%`}
                  percent={analyticsCalc.theoryPct ?? 0}
                  color={(analyticsCalc.theoryPct ?? 0) >= minPct ? "var(--color-primary)" : "var(--color-danger)"}
                />
                <ProgressBarRow
                  label={`Practical / Lab Sessions (${analyticsCalc.practicalCounts.a}/${analyticsCalc.practicalCounts.c})`}
                  valueLabel={analyticsCalc.practicalPct === null ? "No records" : `${analyticsCalc.practicalPct}%`}
                  percent={analyticsCalc.practicalPct ?? 0}
                  color="var(--color-accent)"
                />
              </div>
            </div>
          </div>

          {/* Monthly Attendance Trend */}
          <div className="card" style={{ padding: 14 }}>
            <div className="row" style={{ marginBottom: 10 }}>
              <strong style={{ fontSize: 13 }}>Monthly Attendance Trend</strong>
              <span className="text-muted" style={{ fontSize: 11.5 }}>Dashed line = {minPct}%</span>
            </div>
            {analyticsCalc.monthly.length === 0 ? (
              <p className="text-muted" style={{ margin: "24px 0", textAlign: "center" }}>No recorded sessions in selected range.</p>
            ) : (
              <div style={{ position: "relative", display: "grid", gridTemplateColumns: `repeat(${analyticsCalc.monthly.length}, 1fr)`, gap: 10, alignItems: "end", paddingTop: 10 }}>
                <div
                  style={{
                    position: "absolute",
                    left: 0,
                    right: 0,
                    bottom: `${26 + (minPct / 100) * 108}px`,
                    borderTop: "1.5px dashed var(--color-danger)",
                    opacity: 0.6,
                    pointerEvents: "none",
                  }}
                />
                {analyticsCalc.monthly.map((m) => (
                  <div key={m.month} style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "flex-end", height: 152, gap: 5 }}>
                    <span className="tabular" style={{ fontSize: 11.5, fontWeight: 700, color: m.pct < minPct ? "var(--color-danger)" : "var(--color-primary)" }}>
                      {m.pct}%
                    </span>
                    <div
                      title={`${m.month}: ${m.attended}/${m.conducted}`}
                      style={{
                        width: "100%",
                        maxWidth: 38,
                        height: Math.max(6, Math.round((m.pct / 100) * 108)),
                        borderRadius: "6px 6px 2px 2px",
                        background: m.pct < minPct ? "var(--color-danger)" : "var(--color-primary)",
                      }}
                    />
                    <span className="tabular text-muted" style={{ fontSize: 11 }}>{m.month}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Week-wise & Subject-wise comparison */}
        <div className="grid-2" style={{ gap: 16 }}>
          <div className="card" style={{ padding: 14 }}>
            <strong style={{ fontSize: 13, display: "block", marginBottom: 10 }}>Week-wise Attendance Trend (Recent 8 Weeks)</strong>
            {analyticsCalc.weekly.length === 0 ? (
              <p className="text-muted" style={{ margin: "12px 0" }}>No weekly data for current filter.</p>
            ) : (
              <div className="stack" style={{ gap: 8 }}>
                {analyticsCalc.weekly.map((w) => (
                  <ProgressBarRow
                    key={w.week}
                    label={`${w.week} (${w.attended}/${w.conducted})`}
                    valueLabel={`${w.pct}%`}
                    percent={w.pct}
                    color={w.pct >= minPct ? "var(--color-accent)" : "var(--color-danger)"}
                  />
                ))}
              </div>
            )}
          </div>

          <div className="card" style={{ padding: 14 }}>
            <strong style={{ fontSize: 13, display: "block", marginBottom: 10 }}>Subject-wise Comparison</strong>
            {analyticsCalc.bySubj.length === 0 ? (
              <p className="text-muted" style={{ margin: "12px 0" }}>No subject data for current filter.</p>
            ) : (
              <div className="stack" style={{ gap: 8 }}>
                {analyticsCalc.bySubj.map((sb) => (
                  <ProgressBarRow
                    key={sb.code}
                    label={`${sb.code} (${sb.attended}/${sb.conducted})`}
                    valueLabel={`${sb.pct}%`}
                    percent={sb.pct}
                    color={sb.pct >= minPct ? "var(--color-primary)" : "var(--color-danger)"}
                  />
                ))}
              </div>
            )}
          </div>
        </div>
      </SectionCard>

      {/* 5. Interactive Attendance Calendar */}
      <SectionCard
        title={`Attendance Calendar · ${MONTH_NAMES[calMonth]} ${calYear}`}
        subtitle="Select any date to inspect scheduled classes, holidays, approved leaves, or pending correction requests"
        action={
          <div className="row" style={{ gap: 6 }}>
            <button type="button" className="btn btn-sm" onClick={() => stepMonth(-1)} aria-label="Previous month">
              <ChevronLeft size={14} />
            </button>
            <select
              value={calMonth}
              onChange={(e) => setCalMonth(Number(e.target.value))}
              aria-label="Select month"
              style={{ padding: "4px 8px", borderRadius: 6, border: "1px solid var(--color-border)" }}
            >
              {MONTH_NAMES.map((mn, i) => <option key={mn} value={i}>{mn}</option>)}
            </select>
            <select
              value={calYear}
              onChange={(e) => setCalYear(Number(e.target.value))}
              aria-label="Select year"
              style={{ padding: "4px 8px", borderRadius: 6, border: "1px solid var(--color-border)" }}
            >
              {[2025, 2026, 2027].map((yr) => <option key={yr} value={yr}>{yr}</option>)}
            </select>
            <button type="button" className="btn btn-sm" onClick={() => stepMonth(1)} aria-label="Next month">
              <ChevronRight size={14} />
            </button>
          </div>
        }
      >
        {/* Legend */}
        <div style={{ display: "flex", flexWrap: "wrap", gap: 10, marginBottom: 12, fontSize: 12 }}>
          <span className="pill ok">Present</span>
          <span className="pill err">Absent</span>
          <span className="pill info">Approved Leave / Correction Pending</span>
          <span className="pill warn">Holiday</span>
          <span className="badge">Non-Working / Sunday</span>
          <span className="badge" style={{ borderStyle: "dashed" }}>Unrecorded Session</span>
        </div>

        <div className="grid-2" style={{ gap: 16, alignItems: "start" }}>
          {/* Month grid */}
          <div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(7, minmax(0, 1fr))", gap: 6, marginBottom: 6 }}>
              {WEEKDAYS.map((wd) => (
                <div key={wd} className="text-muted" style={{ textAlign: "center", fontSize: 11.5, fontWeight: 600 }}>
                  {wd}
                </div>
              ))}
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(7, minmax(0, 1fr))", gap: 6 }}>
              {calendarGrid.map((cell, idx) => {
                if (!cell.iso) return <div key={`empty-${idx}`} />;
                const dayRows = calendarIndex.sessByDate.get(cell.iso) || [];
                const hol = calendarIndex.holidayMap.get(cell.iso);
                const isSunday = cell.weekdayIdx === 6;
                const hasPres = dayRows.some((r) => r.status === "Present");
                const hasAbs = dayRows.some((r) => r.status === "Absent");
                const hasLv = dayRows.some((r) => r.status === "Approved Leave") || isDateInApprovedLeave(cell.iso);
                const hasUnrec = dayRows.some((r) => r.status === "Unrecorded");
                const hasPendCorr = calendarIndex.pendingCorrDates.has(cell.iso);
                const isSelected = cell.iso === selectedDate;

                let bg = "var(--color-surface)";
                if (hol?.type === "Holiday") bg = "#FEF3C7";
                else if (hol?.type === "Non-Working" || isSunday) bg = "#F1F5F9";
                else if (hasAbs && hasPres) bg = "#FEF2F2";
                else if (hasAbs) bg = "#FEE2E2";
                else if (hasLv) bg = "#E0F2FE";
                else if (hasPres) bg = "#ECFDF5";

                return (
                  <button
                    key={cell.iso}
                    type="button"
                    onClick={() => setSelectedDate(cell.iso)}
                    style={{
                      padding: "6px 4px",
                      minHeight: 54,
                      borderRadius: 8,
                      border: isSelected ? "2px solid var(--color-primary)" : hasPendCorr ? "1.5px solid var(--color-accent)" : "1px solid var(--color-border)",
                      background: bg,
                      cursor: "pointer",
                      display: "flex",
                      flexDirection: "column",
                      alignItems: "center",
                      justifyContent: "space-between",
                    }}
                  >
                    <span className="tabular" style={{ fontSize: 12.5, fontWeight: isSelected ? 700 : 600, color: "var(--color-text)" }}>
                      {cell.day}
                    </span>
                    <span style={{ display: "flex", gap: 3, alignItems: "center", minHeight: 10 }}>
                      {hasPres && <span title="Present" style={{ width: 6, height: 6, borderRadius: "50%", background: "var(--color-success)" }} />}
                      {hasAbs && <span title="Absent" style={{ width: 6, height: 6, borderRadius: "50%", background: "var(--color-danger)" }} />}
                      {hasLv && <span title="Approved Leave" style={{ width: 6, height: 6, borderRadius: "50%", background: "var(--color-info)" }} />}
                      {hasUnrec && <span title="Unrecorded" style={{ width: 6, height: 6, borderRadius: "50%", border: "1.5px solid #64748B" }} />}
                      {hasPendCorr && <span title="Pending Correction" style={{ width: 6, height: 6, borderRadius: "50%", background: "var(--color-accent)" }} />}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Selected Date Inspection Panel */}
          <div className="card" style={{ padding: 14, background: "var(--color-bg)" }}>
            <div className="row" style={{ marginBottom: 10 }}>
              <strong style={{ fontSize: 14 }}>Sessions on {selectedDate}</strong>
              {selectedDayHoliday && <StatusBadge value={selectedDayHoliday.type} />}
            </div>

            {selectedDayHoliday && (
              <div className="alert" style={{ marginBottom: 10 }}>
                <CalendarIcon size={15} />
                <span>{selectedDayHoliday.title} ({selectedDayHoliday.type})</span>
              </div>
            )}
            {selectedDayEvent && (
              <div className="alert alert-ok" style={{ marginBottom: 10 }}>
                <Info size={15} />
                <span>Academic Calendar: {selectedDayEvent}</span>
              </div>
            )}

            {selectedDaySessions.length === 0 ? (
              <p className="text-muted" style={{ margin: "12px 0" }}>
                No class attendance records on {selectedDate}. Missing records are not treated as absences.
              </p>
            ) : (
              <div className="stack" style={{ gap: 8 }}>
                {selectedDaySessions.map((sess) => (
                  <div key={sess.id} className="list-item" style={{ flexDirection: "column", alignItems: "stretch", gap: 6, background: "var(--color-surface)" }}>
                    <div className="row">
                      <strong>{sess.subject_code} – {sess.subject_name}</strong>
                      <StatusBadge value={sess.status} />
                    </div>
                    <div className="text-muted" style={{ fontSize: 12 }}>
                      {sess.date} · {sess.period} · {sess.session_type} · Room {s(sess.room)} · {sess.faculty_name}
                    </div>
                    {sess.status === "Absent" || sess.status === "Unrecorded" ? (
                      <div className="row" style={{ justifyContent: "flex-end" }}>
                        <button type="button" className="btn btn-sm btn-outline" onClick={() => prefillCorrection(sess)}>
                          <FilePlus2 size={12} /> Request Correction
                        </button>
                      </div>
                    ) : null}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </SectionCard>

      {/* 7. Attendance Shortage & Eligibility Calculator */}
      <AttendanceCalculator records={records} summary={summary} minPct={minPct} />

      {/* 6. Attendance History */}
      <SectionCard
        title={`Attendance Session History (${filteredHistory.length})`}
        subtitle="Verified session-by-session ledger submitted by faculty; unrecorded classes are marked distinctly"
        action={
          allowExport ? (
            <button type="button" className="btn btn-sm btn-outline" onClick={exportHistoryCsv} disabled={filteredHistory.length === 0}>
              <Download size={13} /> Export CSV
            </button>
          ) : null
        }
      >
        <div className="form-grid" style={{ marginBottom: 14 }}>
          <div className="field">
            <label>Search</label>
            <input type="search" value={histSearch} onChange={(e) => { setHistSearch(e.target.value); setHistPage(1); }} placeholder="Subject, faculty, period..." />
          </div>
          <div className="field">
            <label>From Date</label>
            <input type="date" value={histFrom} onChange={(e) => { setHistFrom(e.target.value); setHistPage(1); }} />
          </div>
          <div className="field">
            <label>To Date</label>
            <input type="date" value={histTo} onChange={(e) => { setHistTo(e.target.value); setHistPage(1); }} />
          </div>
          <div className="field">
            <label>Subject</label>
            <select value={histSubj} onChange={(e) => { setHistSubj(e.target.value); setHistPage(1); }}>
              <option value="ALL">All Subjects</option>
              {records.map((r) => <option key={r.subject_code} value={r.subject_code}>{r.subject_code}</option>)}
            </select>
          </div>
          <div className="field">
            <label>Semester</label>
            <select value={histSem} onChange={(e) => { setHistSem(e.target.value); setHistPage(1); }}>
              <option value="ALL">All</option>
              {semesters.map((sem) => <option key={sem} value={String(sem)}>Sem {sem}</option>)}
            </select>
          </div>
          <div className="field">
            <label>Status</label>
            <select value={histStatus} onChange={(e) => { setHistStatus(e.target.value); setHistPage(1); }}>
              <option value="ALL">All Statuses</option>
              <option value="Present">Present</option>
              <option value="Absent">Absent</option>
              <option value="Approved Leave">Approved Leave</option>
              <option value="Unrecorded">Unrecorded</option>
            </select>
          </div>
          <div className="field">
            <label>Session Type</label>
            <select value={histType} onChange={(e) => { setHistType(e.target.value); setHistPage(1); }}>
              <option value="ALL">All Types</option>
              <option value="Theory">Theory</option>
              <option value="Practical">Practical</option>
            </select>
          </div>
        </div>

        {histSlice.length === 0 ? (
          <p className="text-muted" style={{ textAlign: "center", padding: "16px 0" }}>No attendance sessions match your filters.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Day</th>
                  <th>Subject</th>
                  <th>Faculty</th>
                  <th>Period</th>
                  <th>Type</th>
                  <th>Status</th>
                  <th>Recorded Timestamp</th>
                  <th style={{ textAlign: "right" }}>Action</th>
                </tr>
              </thead>
              <tbody>
                {histSlice.map((row) => (
                  <tr key={row.id}>
                    <td className="tabular">{row.date}</td>
                    <td>{row.day}</td>
                    <td><strong>{row.subject_code}</strong> · {row.subject_name}</td>
                    <td>{row.faculty_name}</td>
                    <td className="tabular">{row.period}</td>
                    <td><span className="badge">{row.session_type}</span></td>
                    <td><StatusBadge value={row.status} /></td>
                    <td className="tabular text-muted" style={{ fontSize: 12 }}>{fmtTimestamp(row.recorded_at)}</td>
                    <td style={{ textAlign: "right" }}>
                      {row.status === "Absent" || row.status === "Unrecorded" ? (
                        <button type="button" className="btn btn-sm btn-outline" onClick={() => prefillCorrection(row)}>
                          Dispute
                        </button>
                      ) : (
                        <span className="text-muted" style={{ fontSize: 11.5 }}>Recorded</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {histTotalPages > 1 && (
          <div className="row" style={{ marginTop: 12 }}>
            <span className="text-muted tabular" style={{ fontSize: 12 }}>Page {Math.min(histPage, histTotalPages)} of {histTotalPages}</span>
            <div className="row" style={{ gap: 6 }}>
              <button type="button" className="btn btn-sm" disabled={histPage <= 1} onClick={() => setHistPage((p) => p - 1)}>
                <ChevronLeft size={14} /> Prev
              </button>
              <button type="button" className="btn btn-sm" disabled={histPage >= histTotalPages} onClick={() => setHistPage((p) => p + 1)}>
                Next <ChevronRight size={14} />
              </button>
            </div>
          </div>
        )}
      </SectionCard>

      {/* 8. Attendance Correction Requests */}
      <div id="sec-corrections">
        <SectionCard
          title={`Attendance Correction Requests (${corrections.length})`}
          subtitle="Requests route to Faculty (and HOD when session is >48h locked). Students cannot directly edit official records."
          action={
            <button type="button" className="btn btn-sm btn-primary" onClick={() => { setCorrErr(""); setCorrOpen((v) => !v); }}>
              <FilePlus2 size={13} /> {corrOpen ? "Hide Form" : "New Correction Request"}
            </button>
          }
        >
          {corrOpen && (
            <form onSubmit={submitCorrection} className="card stack" style={{ padding: 14, background: "var(--color-bg)", marginBottom: 16 }}>
              <strong style={{ fontSize: 13.5 }}>Submit Attendance Correction Request</strong>
              {corrErr && <div className="alert alert-err">{corrErr}</div>}
              <div className="form-grid">
                <div className="field">
                  <label>Subject</label>
                  <select value={corrSubject} onChange={(e) => { setCorrSubject(e.target.value); setCorrSessionId(null); }}>
                    {records.map((r) => <option key={r.subject_code} value={r.subject_code}>{r.subject_code} – {r.subject_name}</option>)}
                  </select>
                </div>
                <div className="field">
                  <label>Date of Disputed Class</label>
                  <input type="date" value={corrDate} onChange={(e) => { setCorrDate(e.target.value); setCorrSessionId(null); }} required />
                </div>
                <div className="field">
                  <label>Period / Session</label>
                  <input value={corrPeriod} onChange={(e) => { setCorrPeriod(e.target.value); setCorrSessionId(null); }} placeholder="e.g. 11:15-12:15" required />
                </div>
                <div className="field">
                  <label>Existing Status (Read-Only)</label>
                  <input value={matchedSession ? matchedSession.status : "Not Recorded"} disabled />
                </div>
                <div className="field">
                  <label>Requested Correction</label>
                  <select value={corrReqStatus} onChange={(e) => setCorrReqStatus(e.target.value)}>
                    <option value="Present">Present</option>
                    <option value="Approved Leave">Approved Leave</option>
                  </select>
                </div>
                {allowDoc && (
                  <div className="field">
                    <label>Supporting Document (Optional PDF/PNG/JPG ≤ 2 MB)</label>
                    <input type="file" accept=".pdf,image/png,image/jpeg" onChange={(e) => setCorrFile(e.target.files?.[0] || null)} />
                  </div>
                )}
              </div>
              <div className="field">
                <label>Reason for Correction</label>
                <textarea
                  rows={2}
                  value={corrReason}
                  onChange={(e) => setCorrReason(e.target.value)}
                  placeholder="Describe why the recorded attendance needs correction (minimum 10 characters)..."
                  required
                />
              </div>
              <div className="row" style={{ justifyContent: "flex-end" }}>
                <button type="button" className="btn btn-sm" onClick={() => setCorrOpen(false)}>Cancel</button>
                <button type="submit" className="btn btn-sm btn-primary" disabled={corrBusy}>
                  {corrBusy ? "Submitting..." : "Submit for Faculty/HOD Review"}
                </button>
              </div>
            </form>
          )}

          {corrections.length === 0 ? (
            <p className="text-muted" style={{ margin: 0 }}>No correction requests submitted yet.</p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Request ID</th>
                    <th>Submitted</th>
                    <th>Subject</th>
                    <th>Session Date & Period</th>
                    <th>Change</th>
                    <th>Status</th>
                    <th>Reviewer</th>
                    <th>Reviewer Response</th>
                    <th>Last Updated</th>
                  </tr>
                </thead>
                <tbody>
                  {corrections.map((c) => (
                    <tr key={s(c.id)}>
                      <td><strong>{s(c.id)}</strong></td>
                      <td className="tabular">{fmtTimestamp(c.submitted_at)}</td>
                      <td>{s(c.subject_code)} · {s(c.subject_name)}</td>
                      <td className="tabular">{s(c.session_date)} ({s(c.period)})</td>
                      <td>{s(c.existing_status)} → <strong>{s(c.requested_status)}</strong></td>
                      <td><StatusBadge value={c.status} /></td>
                      <td>{s(c.assigned_reviewer)}</td>
                      <td className="text-muted">{s(c.reviewer_response)}</td>
                      <td className="tabular text-muted" style={{ fontSize: 12 }}>{fmtTimestamp(c.last_updated_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </SectionCard>
      </div>

      {/* 9. Student Leave History (within Attendance Management only) */}
      <div id="sec-leaves">
        <SectionCard
          title={`Leave Applications (${leaves.length})`}
          subtitle="Apply using the top-right Apply for Leave button; approved leave days reflect on the calendar"
        >
          {leaves.length === 0 ? (
            <p className="text-muted" style={{ margin: 0 }}>No student leave applications submitted yet.</p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Leave ID</th>
                    <th>From Date</th>
                    <th>To Date</th>
                    <th>Reason</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {leaves.map((lv) => (
                    <tr key={s(lv.id)}>
                      <td><strong>{s(lv.id)}</strong></td>
                      <td className="tabular">{s(lv.from_date)}</td>
                      <td className="tabular">{s(lv.to_date)}</td>
                      <td>{s(lv.reason)}</td>
                      <td><StatusBadge value={lv.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </SectionCard>
      </div>

      {/* Subject Detail Modal */}
      <Modal
        open={!!detailSubject}
        title={detailSubject ? `${detailSubject.subject_code} – ${detailSubject.subject_name}` : "Subject Attendance"}
        onClose={() => setDetailSubject(null)}
      >
        {detailSubject && (
          <div className="stack" style={{ gap: 14 }}>
            <div className="kv-grid">
              <div><div className="kv-key">Faculty</div><div className="kv-val">{detailSubject.faculty_name}</div></div>
              <div><div className="kv-key">Type / Credits</div><div className="kv-val">{detailSubject.subject_type} · {detailSubject.credits} Credits</div></div>
              <div><div className="kv-key">Conducted / Attended</div><div className="kv-val">{detailSubject.attended} / {detailSubject.conducted} ({detailSubject.percentage ?? 0}%)</div></div>
              <div><div className="kv-key">Eligibility Status</div><div className="kv-val"><StatusBadge value={detailSubject.status} /></div></div>
              <div>
                <div className="kv-key">Projection vs {minPct}%</div>
                <div className="kv-val">
                  {detailSubject.classes_needed > 0
                    ? `Attend next ${detailSubject.classes_needed} class(es)`
                    : `Can miss ${detailSubject.safe_misses} class(es)`}
                </div>
              </div>
              <div><div className="kv-key">Last Marked</div><div className="kv-val">{fmtTimestamp(detailSubject.last_marked_at)}</div></div>
            </div>

            <div>
              <strong style={{ fontSize: 13, display: "block", marginBottom: 8 }}>Recent Session History ({detailSessions.length})</strong>
              {detailSessions.length === 0 ? (
                <p className="text-muted">No session logs recorded yet.</p>
              ) : (
                <div className="stack" style={{ gap: 6, maxHeight: 260, overflowY: "auto" }}>
                  {detailSessions.slice(0, 15).map((ss) => (
                    <div key={ss.id} className="list-item" style={{ padding: "8px 10px" }}>
                      <div>
                        <span className="tabular" style={{ fontWeight: 600, fontSize: 12.5 }}>{ss.date} ({ss.day})</span>
                        <span className="text-muted" style={{ fontSize: 12, marginLeft: 8 }}>{ss.period} · {ss.room}</span>
                      </div>
                      <div className="row" style={{ gap: 8 }}>
                        <StatusBadge value={ss.status} />
                        {(ss.status === "Absent" || ss.status === "Unrecorded") && (
                          <button
                            type="button"
                            className="btn btn-sm btn-outline"
                            onClick={() => {
                              setDetailSubject(null);
                              prefillCorrection(ss);
                            }}
                          >
                            <Clock size={12} /> Dispute
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </Modal>

      {/* Apply for Student Leave Modal */}
      <Modal open={leaveOpen} title="Apply for Leave" onClose={() => setLeaveOpen(false)}>
        <p className="text-muted" style={{ marginTop: 0 }}>
          Submitted leave requests route to HOD review. Approved leaves automatically reflect on your attendance calendar.
        </p>
        {leaveErr && <div className="alert alert-err" style={{ marginBottom: 12 }}>{leaveErr}</div>}
        <form onSubmit={submitLeave} className="stack">
          <div className="form-grid">
            <div className="field">
              <label>From Date</label>
              <input type="date" value={leaveFrom} onChange={(e) => setLeaveFrom(e.target.value)} required />
            </div>
            <div className="field">
              <label>To Date</label>
              <input type="date" value={leaveTo} onChange={(e) => setLeaveTo(e.target.value)} required />
            </div>
          </div>
          <div className="field">
            <label>Reason for Leave</label>
            <textarea
              rows={3}
              value={leaveReason}
              onChange={(e) => setLeaveReason(e.target.value)}
              placeholder="Provide medical, academic, or personal reason (minimum 5 characters)..."
              required
            />
          </div>
          <div className="row" style={{ justifyContent: "flex-end", marginTop: 4 }}>
            <button type="button" className="btn btn-sm" onClick={() => setLeaveOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-sm btn-primary" disabled={leaveBusy}>
              {leaveBusy ? "Submitting..." : "Submit Leave Application"}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
