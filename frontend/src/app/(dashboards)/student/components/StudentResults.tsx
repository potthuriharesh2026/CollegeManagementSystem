"use client";

import React, { useState } from "react";
import {
  AlertTriangle,
  Award,
  BarChart3,
  BookOpen,
  ChevronDown,
  ChevronRight,
  Download,
  FileText,
  GraduationCap,
  Info,
  Printer,
  RefreshCw,
} from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { KpiCard, Modal, ProgressBarRow, SectionCard, StatusBadge } from "@/components/ui/Primitives";

interface StudentResultsProps {
  data: Record<string, unknown>;
  onUpdated: (msg: string) => void;
  navigate: (mod: string) => void;
}

function s(v: unknown, fallback = "—"): string {
  if (v === null || v === undefined || v === "") return fallback;
  return String(v);
}

export default function StudentResults({ data, onUpdated, navigate }: StudentResultsProps) {
  const overview = (data.overview || {}) as Record<string, unknown>;
  const regConfig = (data.regulation_config || {}) as Record<string, unknown>;
  const gradingScale = (Array.isArray(regConfig.grading_scale) ? regConfig.grading_scale : []) as Record<string, unknown>[];
  const currentMarks = (Array.isArray(data.current_semester_marks) ? data.current_semester_marks : []) as Record<string, unknown>[];
  const internals = (Array.isArray(data.internal_assessments) ? data.internal_assessments : []) as Record<string, unknown>[];
  const semesterResults = (Array.isArray(data.semester_results) ? data.semester_results : []) as Record<string, unknown>[];
  const pendingPubs = (Array.isArray(data.pending_publications) ? data.pending_publications : []) as Record<string, unknown>[];
  const backlogs = (Array.isArray(data.backlogs) ? data.backlogs : []) as Record<string, unknown>[];
  const history = (Array.isArray(data.history) ? data.history : []) as Record<string, unknown>[];
  const revaluation = (data.revaluation || {}) as Record<string, unknown>;
  const revSubjects = (Array.isArray(revaluation.published_subjects) ? revaluation.published_subjects : []) as Record<string, unknown>[];
  const revRequests = (Array.isArray(revaluation.requests) ? revaluation.requests : []) as Record<string, unknown>[];
  const analytics = (data.analytics || {}) as Record<string, unknown>;
  const sgpaTrend = (Array.isArray(analytics.sgpa_trend) ? analytics.sgpa_trend : []) as Record<string, unknown>[];
  const gradeDist = (Array.isArray(analytics.grade_distribution) ? analytics.grade_distribution : []) as Record<string, unknown>[];
  const subjCompare = (Array.isArray(analytics.subject_comparison) ? analytics.subject_comparison : []) as Record<string, unknown>[];

  const [expandedSem, setExpandedSem] = useState<number | null>(
    semesterResults.length ? Number(semesterResults[0].semester) : null
  );
  const [internalFilter, setInternalFilter] = useState("ALL");
  const [memo, setMemo] = useState<Record<string, unknown> | null>(null);
  const [errMsg, setErrMsg] = useState("");

  // Quick Revaluation / Result Issue form
  const [revCode, setRevCode] = useState<string>(String(revSubjects[0]?.subject_code || "CS401"));
  const [revType, setRevType] = useState("Revaluation");
  const [revReason, setRevReason] = useState("");
  const [revBusy, setRevBusy] = useState(false);

  async function openMarksMemo(semester: number) {
    setErrMsg("");
    try {
      const res = await boltFetch<{ ok: boolean; memo?: Record<string, unknown> }>(`/api/student/results/memo/${semester}`);
      if (res.ok && res.memo) setMemo(res.memo);
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "Marks memo not available.");
    }
  }

  function downloadMemoTxt(m: Record<string, unknown>) {
    const subs = Array.isArray(m.subjects) ? (m.subjects as Record<string, unknown>[]) : [];
    const lines = [
      `OFFICIAL MARKS MEMORANDUM — ${s(m.institution)}`,
      `Memo Reference: ${s(m.memo_ref)} | Published: ${s(m.published_at)}`,
      `Student: ${s(m.student_name)} | Roll No: ${s(m.roll_no)} | ID: ${s(m.student_id)}`,
      `Programme: ${s(m.course)} | Regulation: ${s(m.regulation)} | Academic Year: ${s(m.academic_year)}`,
      `Semester: ${s(m.semester)} (${s(m.exam_session)})`,
      "",
      "SUBJECT PERFORMANCE:",
      ...subs.map((x) => `- ${s(x.subject_code)} ${s(x.subject_name)}: ${s(x.total)}/${s(x.max_marks)} | Grade ${s(x.grade)} (GP ${s(x.grade_points)}) | Credits ${s(x.credits)} [${s(x.result_status)}]`),
      "",
      `SGPA: ${s(m.sgpa)} | CGPA: ${s(m.cgpa)} | Credits Earned: ${s(m.credits_earned)} | Status: ${s(m.result_status)}`,
      `${s(m.authorized_by)}`,
    ];
    const blob = new Blob([lines.join("\n")], { type: "text/plain;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${s(m.memo_ref, "marks_memo")}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function submitRevaluation(e: React.FormEvent) {
    e.preventDefault();
    setErrMsg("");
    setRevBusy(true);
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/exams/revaluation", {
        method: "POST",
        body: JSON.stringify({ subject_code: revCode, service_type: revType, reason: revReason }),
      });
      setRevReason("");
      onUpdated(res.message || "Application submitted.");
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "Could not submit revaluation request.");
    } finally {
      setRevBusy(false);
    }
  }

  const creditsEarned = Number(overview.credits_earned ?? 0);
  const creditsReq = Number(overview.credits_required ?? 160);
  const creditPct = creditsReq > 0 ? Math.min(100, Math.round((creditsEarned / creditsReq) * 100)) : 0;
  const filteredInternals = internals.filter((m) => internalFilter === "ALL" || s(m.subject_code) === internalFilter);

  return (
    <div className="stack" style={{ gap: 18 }}>
      <div className="cms-page-head">
        <div>
          <h1 className="page-title">Results & Marks</h1>
          <p className="text-muted" style={{ margin: "2px 0 0" }}>
            Published examination results, regulation {s(overview.regulation, "R23")} SGPA/CGPA, internal assessments & official grade cards
          </p>
        </div>
        <StatusBadge value={overview.academic_status || "In Progress"} />
      </div>

      {errMsg && (
        <div className="alert alert-err" role="alert">
          <span>{errMsg}</span>
          <button type="button" className="btn btn-sm" onClick={() => setErrMsg("")}>Dismiss</button>
        </div>
      )}

      {/* A. Results Overview KPIs (Published values only) */}
      <section className="kpi-grid">
        <KpiCard label="Current CGPA" value={overview.current_cgpa !== null ? s(overview.current_cgpa) : "Not Published"} sub={`Regulation ${s(overview.regulation, "R23")}`} tone="success" icon={<GraduationCap size={16} />} />
        <KpiCard label="Latest Published SGPA" value={overview.latest_sgpa !== null ? s(overview.latest_sgpa) : "—"} sub={overview.latest_semester ? `Semester ${s(overview.latest_semester)}` : "Pending"} icon={<Award size={16} />} />
        <KpiCard label="Credits Earned" value={`${creditsEarned} / ${creditsReq}`} sub={`${creditPct}% of degree total`} icon={<BookOpen size={16} />} />
        <KpiCard label="Completed Semesters" value={s(overview.completed_semesters, "0")} sub="Official published memos" icon={<FileText size={16} />} />
        <KpiCard label="Backlog Subjects" value={s(overview.backlog_count, "0")} sub="From published results" tone={Number(overview.backlog_count ?? 0) > 0 ? "danger" : "success"} icon={<AlertTriangle size={16} />} />
      </section>

      {pendingPubs.length > 0 && (
        <div className="alert">
          <Info size={15} />
          <span>
            {pendingPubs.map((p) => `Semester ${s(p.semester)} (${s(p.status)})`).join(", ")} — marks & SGPA remain hidden until Principal publication approval.
          </span>
        </div>
      )}

      {/* B. Current Semester Marks */}
      <SectionCard title="Current Semester Subject Marks" subtitle="Shows published scores only; unpublished evaluations display 'Not Published Yet'">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Subject</th>
                <th>Credits</th>
                <th>Mid-I</th>
                <th>Mid-II</th>
                <th>Practical</th>
                <th>External</th>
                <th>Total</th>
                <th>Grade / GP</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {currentMarks.map((r) => (
                <tr key={s(r.subject_code)}>
                  <td><strong>{s(r.subject_code)}</strong> · {s(r.subject_name)}</td>
                  <td className="tabular">{s(r.credits)}</td>
                  <td className="tabular">{r.mid1_marks !== null && r.mid1_marks !== undefined ? s(r.mid1_marks) : <span className="text-muted">Not Published Yet</span>}</td>
                  <td className="tabular">{r.mid2_marks !== null && r.mid2_marks !== undefined ? s(r.mid2_marks) : <span className="text-muted">Not Published Yet</span>}</td>
                  <td className="tabular">{r.practical_marks !== null && r.practical_marks !== undefined ? s(r.practical_marks) : "—"}</td>
                  <td className="tabular">{r.external_marks !== null && r.external_marks !== undefined ? s(r.external_marks) : <span className="text-muted">Not Published Yet</span>}</td>
                  <td className="tabular"><strong>{r.total_marks !== null && r.total_marks !== undefined ? s(r.total_marks) : "—"}</strong></td>
                  <td className="tabular">{r.grade ? `${s(r.grade)} (${s(r.grade_points)})` : "—"}</td>
                  <td><StatusBadge value={r.result_status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>

      {/* C. Internal Assessment Breakdown */}
      <SectionCard
        title={`Internal Assessment Marks (${filteredInternals.length})`}
        subtitle="Faculty-entered assessment components; unpublished items never show zero or hidden scores"
        action={
          <select
            value={internalFilter}
            onChange={(e) => setInternalFilter(e.target.value)}
            style={{ padding: "4px 8px", borderRadius: 6, border: "1px solid var(--color-border)" }}
          >
            <option value="ALL">All Subjects</option>
            {Array.from(new Set(internals.map((i) => s(i.subject_code)))).map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        }
      >
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Subject</th>
                <th>Assessment Component</th>
                <th>Weightage</th>
                <th>Date</th>
                <th>Faculty</th>
                <th>Obtained / Max</th>
                <th>Publication Status</th>
              </tr>
            </thead>
            <tbody>
              {filteredInternals.map((m) => (
                <tr key={s(m.id)}>
                  <td><strong>{s(m.subject_code)}</strong> · {s(m.subject_name)}</td>
                  <td>{s(m.component_type)}</td>
                  <td>{s(m.weightage)}</td>
                  <td className="tabular">{s(m.assessment_date)}</td>
                  <td>{s(m.faculty_name)}</td>
                  <td className="tabular">
                    {m.published ? (
                      <strong>{s(m.marks)} / {s(m.max_marks)}</strong>
                    ) : (
                      <span className="text-muted">Not Published Yet ({s(m.max_marks)} max)</span>
                    )}
                  </td>
                  <td><StatusBadge value={m.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>

      {/* D & H. Semester-wise Published Results + Expandable Marks & Memo */}
      <SectionCard title={`Semester-wise Published Results (${semesterResults.length})`} subtitle="Expand any semester for full subject breakdown or download official Marks Memo">
        {semesterResults.length === 0 ? (
          <p className="text-muted" style={{ margin: 0 }}>No semester results published yet.</p>
        ) : (
          <div className="stack" style={{ gap: 12 }}>
            {semesterResults.map((sem) => {
              const semNo = Number(sem.semester);
              const isOpen = expandedSem === semNo;
              const subs = Array.isArray(sem.subjects) ? (sem.subjects as Record<string, unknown>[]) : [];
              return (
                <div key={semNo} className="card" style={{ padding: 14, background: "var(--color-bg)" }}>
                  <div className="row" style={{ flexWrap: "wrap", gap: 8 }}>
                    <button
                      type="button"
                      className="btn btn-sm"
                      onClick={() => setExpandedSem(isOpen ? null : semNo)}
                    >
                      {isOpen ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                      <strong>Semester {semNo} · {s(sem.academic_year)} ({s(sem.exam_session)})</strong>
                    </button>
                    <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
                      <span className="badge tabular">SGPA: {s(sem.sgpa)}</span>
                      <span className="badge tabular">CGPA: {s(sem.cgpa)}</span>
                      <span className="badge tabular">Credits: {s(sem.credits)}/{s(sem.credits_registered, s(sem.credits))}</span>
                      <StatusBadge value={sem.result_status || sem.status} />
                      <button type="button" className="btn btn-sm btn-primary" onClick={() => openMarksMemo(semNo)}>
                        <FileText size={13} /> Marks Memo
                      </button>
                    </div>
                  </div>

                  {isOpen && subs.length > 0 && (
                    <div className="table-wrap" style={{ marginTop: 12, background: "var(--color-surface)", borderRadius: 8 }}>
                      <table>
                        <thead>
                          <tr>
                            <th>Code</th>
                            <th>Subject</th>
                            <th>Credits</th>
                            <th>Internal</th>
                            <th>External</th>
                            <th>Total</th>
                            <th>Grade (GP)</th>
                            <th>Result</th>
                          </tr>
                        </thead>
                        <tbody>
                          {subs.map((sr) => (
                            <tr key={s(sr.id)}>
                              <td><strong>{s(sr.subject_code)}</strong></td>
                              <td>{s(sr.subject_name)}</td>
                              <td className="tabular">{s(sr.credits)}</td>
                              <td className="tabular">{s(sr.internal)}</td>
                              <td className="tabular">{s(sr.external)}</td>
                              <td className="tabular"><strong>{s(sr.total)}/{s(sr.max_marks)}</strong></td>
                              <td className="tabular">{s(sr.grade)} ({s(sr.grade_points)})</td>
                              <td><StatusBadge value={sr.result_status} /></td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </SectionCard>

      {/* E & K. Performance Analytics & Regulation Grading Rules */}
      <div className="grid-2">
        <SectionCard title="Published SGPA Trend & Credit Progress" subtitle="Calculated from officially published results only">
          <div className="stack" style={{ gap: 12 }}>
            <ProgressBarRow label={`Credits Earned (${creditsEarned}/${creditsReq})`} valueLabel={`${creditPct}%`} percent={creditPct} color="var(--color-primary)" />
            {sgpaTrend.map((pt) => (
              <ProgressBarRow
                key={s(pt.semester)}
                label={`${s(pt.semester)} (CGPA ${s(pt.cgpa)})`}
                valueLabel={`SGPA ${s(pt.sgpa)} / 10`}
                percent={Math.min(100, Number(pt.sgpa ?? 0) * 10)}
                color="var(--color-accent)"
              />
            ))}
            {gradeDist.length > 0 && (
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap", paddingTop: 6 }}>
                {gradeDist.map((gd) => (
                  <span key={s(gd.grade)} className="badge"><BarChart3 size={11} /> Grade {s(gd.grade)}: {s(gd.count)}</span>
                ))}
              </div>
            )}
          </div>
        </SectionCard>

        <SectionCard title="Subject Marks Comparison & R23 Scale" subtitle="Published subject totals">
          <div className="stack" style={{ gap: 8 }}>
            {subjCompare.slice(0, 5).map((sc) => (
              <ProgressBarRow
                key={s(sc.subject)}
                label={`${s(sc.subject)} (Int ${s(sc.internal)} + Ext ${s(sc.external)})`}
                valueLabel={`${s(sc.total)}%`}
                percent={Math.min(100, Number(sc.total ?? 0))}
                color={Number(sc.total ?? 0) >= 40 ? "var(--color-success)" : "var(--color-danger)"}
              />
            ))}
            {gradingScale.length > 0 && (
              <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 6 }}>
                {gradingScale.map((g) => (
                  <span key={s(g.grade)} className="badge">{s(g.grade)}: {s(g.points)}pt ({s(g.range)})</span>
                ))}
              </div>
            )}
          </div>
        </SectionCard>
      </div>

      {/* F & J. Backlog Management + Revaluation Applications */}
      <div className="grid-2">
        <SectionCard
          title={`Backlog Subjects (${backlogs.length})`}
          subtitle="Updated strictly from published results"
          action={
            <button type="button" className="btn btn-sm btn-outline" onClick={() => navigate("Examination Management")}>
              Apply Supplementary
            </button>
          }
        >
          {backlogs.length === 0 ? (
            <p className="text-muted" style={{ margin: 0 }}>No active backlogs.</p>
          ) : (
            <div className="stack" style={{ gap: 8 }}>
              {backlogs.map((b) => (
                <div key={s(b.subject_code)} className="list-item">
                  <div>
                    <strong>{s(b.subject_code)} · {s(b.subject_name)}</strong>
                    <div className="text-muted" style={{ fontSize: 12 }}>
                      Sem {s(b.original_semester)} · {s(b.credits)} Credits · Scored {s(b.marks)}/{s(b.max_marks)} (Grade {s(b.grade)})
                    </div>
                  </div>
                  <StatusBadge value={b.clearance_status} />
                </div>
              ))}
            </div>
          )}
        </SectionCard>

        <SectionCard title={`Revaluation & Result Services (${revRequests.length})`} subtitle="Routed to Examination Controller">
          <form onSubmit={submitRevaluation} className="stack" style={{ gap: 8, marginBottom: 12 }}>
            <div className="form-grid">
              <div className="field">
                <label>Published Subject</label>
                <select value={revCode} onChange={(e) => setRevCode(e.target.value)}>
                  {revSubjects.map((h) => (
                    <option key={s(h.subject_code)} value={s(h.subject_code)}>
                      {s(h.subject_code)} – {s(h.subject_name)} ({s(h.marks)}/{s(h.max_marks)})
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label>Service Type</label>
                <select value={revType} onChange={(e) => setRevType(e.target.value)}>
                  <option value="Revaluation">Revaluation</option>
                  <option value="Recounting">Recounting</option>
                  <option value="Photocopy">Answer Script Photocopy</option>
                  <option value="Result Discrepancy">Result Discrepancy</option>
                </select>
              </div>
            </div>
            <div className="row" style={{ gap: 8 }}>
              <input
                value={revReason}
                onChange={(e) => setRevReason(e.target.value)}
                placeholder="Reason or discrepancy note..."
                style={{ flex: 1, height: 34, padding: "0 10px", borderRadius: 8, border: "1px solid var(--color-border)" }}
              />
              <button type="submit" className="btn btn-sm btn-primary" disabled={revBusy}>
                <RefreshCw size={13} /> Apply
              </button>
            </div>
          </form>

          {revRequests.map((rv) => (
            <div key={s(rv.id)} className="list-item" style={{ padding: "8px 10px" }}>
              <span><strong>{s(rv.id)}</strong> · {s(rv.subject_code)} ({s(rv.service_type, "Revaluation")})</span>
              <StatusBadge value={rv.status} />
            </div>
          ))}
        </SectionCard>
      </div>

      {/* G. Published Examination Result History */}
      <SectionCard title={`Published Result History (${history.length})`} subtitle="Separate attempt records">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Session</th>
                <th>Sem</th>
                <th>Subject</th>
                <th>Marks</th>
                <th>Grade</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {history.map((h) => (
                <tr key={s(h.id)}>
                  <td>{s(h.session)}</td>
                  <td>Sem {s(h.semester)}</td>
                  <td><strong>{s(h.subject_code)}</strong> · {s(h.subject_name)}</td>
                  <td className="tabular">{s(h.marks)}/{s(h.max_marks)}</td>
                  <td>{s(h.grade)}</td>
                  <td><StatusBadge value={h.result_status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>

      {/* H. Official Marks Memo Modal */}
      <Modal open={!!memo} title={memo ? `Official Marks Memorandum · Sem ${s(memo.semester)}` : "Marks Memo"} onClose={() => setMemo(null)}>
        {memo && (
          <div className="stack" style={{ gap: 12 }}>
            <div className="row">
              <strong>{s(memo.institution)}</strong>
              <span className="pill ok">Verified Official Copy</span>
            </div>
            <div className="kv-grid">
              <div><div className="kv-key">Memo Reference</div><div className="kv-val">{s(memo.memo_ref)}</div></div>
              <div><div className="kv-key">Student</div><div className="kv-val">{s(memo.student_name)} ({s(memo.roll_no)})</div></div>
              <div><div className="kv-key">Programme & Reg</div><div className="kv-val">{s(memo.course)} · {s(memo.regulation)}</div></div>
              <div><div className="kv-key">Session / Published</div><div className="kv-val">{s(memo.exam_session)} · {s(memo.published_at)}</div></div>
              <div><div className="kv-key">SGPA / CGPA</div><div className="kv-val"><strong>{s(memo.sgpa)} / {s(memo.cgpa)}</strong></div></div>
              <div><div className="kv-key">Result Status</div><div className="kv-val"><StatusBadge value={memo.result_status} /></div></div>
            </div>
            <div className="text-muted" style={{ fontSize: 12 }}>{s(memo.authorized_by)}</div>
            <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
              <button type="button" className="btn btn-sm btn-outline" onClick={() => downloadMemoTxt(memo)}>
                <Download size={13} /> Download Memo
              </button>
              <button type="button" className="btn btn-sm btn-primary" onClick={() => window.print()}>
                <Printer size={13} /> Print Memo
              </button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
