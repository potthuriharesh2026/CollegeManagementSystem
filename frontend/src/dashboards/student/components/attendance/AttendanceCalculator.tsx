"use client";

import React, { useMemo, useState } from "react";
import { Info } from "lucide-react";
import { ProgressBarRow, SectionCard } from "@/components/ui/Primitives";
import { calcNeeded, calcSafeMisses, s, type SubjectRow } from "./attendanceUtils";

interface Props {
  records: SubjectRow[];
  summary: Record<string, unknown>;
  minPct: number;
}

export default function AttendanceCalculator({ records, summary, minPct }: Props) {
  const [calcTarget, setCalcTarget] = useState("OVERALL");
  const [futureAttend, setFutureAttend] = useState(5);
  const [futureMiss, setFutureMiss] = useState(0);

  const calcStats = useMemo(() => {
    let baseAtt = Number(summary.total_attended ?? 0);
    let baseCond = Number(summary.total_conducted ?? 0);
    let label = "Overall Aggregate";
    if (calcTarget !== "OVERALL") {
      const sub = records.find((r) => r.subject_code === calcTarget);
      if (sub) {
        baseAtt = sub.attended;
        baseCond = sub.conducted;
        label = `${sub.subject_code} – ${sub.subject_name}`;
      }
    }
    const curPct = baseCond > 0 ? Math.round((baseAtt / baseCond) * 1000) / 10 : 0;
    const needed = calcNeeded(baseAtt, baseCond, minPct);
    const safeMiss = calcSafeMisses(baseAtt, baseCond, minPct);
    const fAtt = Math.max(0, Math.floor(Number(futureAttend) || 0));
    const fMiss = Math.max(0, Math.floor(Number(futureMiss) || 0));
    const projCond = baseCond + fAtt + fMiss;
    const projAtt = baseAtt + fAtt;
    const projPct = projCond > 0 ? Math.round((projAtt / projCond) * 1000) / 10 : 0;
    return { label, baseAtt, baseCond, curPct, needed, safeMiss, fAtt, fMiss, projAtt, projCond, projPct };
  }, [calcTarget, records, summary, minPct, futureAttend, futureMiss]);

  return (
    <SectionCard
      title="Attendance Shortage & Eligibility Projection Calculator"
      subtitle="Uses formula: (Attended + Future Attended) / (Conducted + Future Sessions) × 100"
      action={<span className="pill warn">Estimate Only — Non-Binding</span>}
    >
      <div className="alert" style={{ marginBottom: 14 }}>
        <Info size={15} />
        <span>
          Calculations are mathematical estimates using current institutional policy ({minPct}% minimum). Official examination eligibility is decided solely by Examination Controller & institutional policy.
        </span>
      </div>

      <div className="form-grid" style={{ marginBottom: 14 }}>
        <div className="field">
          <label>Subject or Aggregate</label>
          <select value={calcTarget} onChange={(e) => setCalcTarget(e.target.value)}>
            <option value="OVERALL">Overall Attendance ({s(summary.total_attended, "0")}/{s(summary.total_conducted, "0")})</option>
            {records.map((r) => (
              <option key={r.subject_code} value={r.subject_code}>
                {r.subject_code} – {r.subject_name} ({r.attended}/{r.conducted})
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label>Planned Future Attended Sessions</label>
          <input
            type="number"
            min={0}
            max={100}
            value={futureAttend}
            onChange={(e) => setFutureAttend(Math.max(0, Number(e.target.value)))}
          />
        </div>
        <div className="field">
          <label>Planned Future Absences</label>
          <input
            type="number"
            min={0}
            max={100}
            value={futureMiss}
            onChange={(e) => setFutureMiss(Math.max(0, Number(e.target.value)))}
          />
        </div>
      </div>

      <div className="grid-2" style={{ gap: 14 }}>
        <div className="kv-grid card" style={{ padding: 14, background: "var(--color-bg)" }}>
          <div><div className="kv-key">Selected Scope</div><div className="kv-val">{calcStats.label}</div></div>
          <div><div className="kv-key">Current Attendance</div><div className="kv-val">{calcStats.curPct}% ({calcStats.baseAtt}/{calcStats.baseCond})</div></div>
          <div><div className="kv-key">Policy Requirement</div><div className="kv-val">{minPct}%</div></div>
          <div>
            <div className="kv-key">Classes Needed to Reach {minPct}%</div>
            <div className="kv-val" style={{ color: calcStats.needed > 0 ? "var(--color-danger)" : "var(--color-success)" }}>
              {calcStats.needed > 0 ? `${calcStats.needed} consecutive class(es)` : "Threshold met (0 needed)"}
            </div>
          </div>
          <div>
            <div className="kv-key">Safe Absences Allowed</div>
            <div className="kv-val" style={{ color: calcStats.safeMiss > 0 ? "var(--color-success)" : "var(--color-warning)" }}>
              {calcStats.safeMiss > 0 ? `Up to ${calcStats.safeMiss} class(es)` : "0 safe absences available"}
            </div>
          </div>
        </div>

        <div className="card" style={{ padding: 14, display: "flex", flexDirection: "column", justifyContent: "center", gap: 10 }}>
          <div className="row">
            <strong style={{ fontSize: 13.5 }}>Estimated Projected Attendance</strong>
            <span className={`pill ${calcStats.projPct >= minPct ? "ok" : "err"}`}>{calcStats.projPct}%</span>
          </div>
          <ProgressBarRow
            label={`Estimated (${calcStats.projAtt} / ${calcStats.projCond} sessions)`}
            valueLabel={`${calcStats.projPct}%`}
            percent={calcStats.projPct}
            color={calcStats.projPct >= minPct ? "var(--color-success)" : "var(--color-danger)"}
          />
          <div className="text-muted" style={{ fontSize: 12 }}>
            Scenario: +{calcStats.fAtt} attended and +{calcStats.fMiss} missed over current {calcStats.baseCond} conducted sessions.
          </div>
        </div>
      </div>
    </SectionCard>
  );
}
