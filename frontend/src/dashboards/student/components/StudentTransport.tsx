"use client";

import React, { useMemo, useState } from "react";
import {
  AlertTriangle,
  Bell,
  Bus,
  CheckCircle2,
  Clock,
  CreditCard,
  MapPin,
  RefreshCw,
  Search,
  Wallet,
} from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { fmtMoney, KpiCard, Modal, SectionCard, StatusBadge } from "@/components/ui/Primitives";

interface StudentTransportProps {
  data: Record<string, unknown>;
  onUpdated: (msg: string) => void;
  navigate: (mod: string) => void;
}

const CHANGE_TYPES = [
  "Route Change",
  "Pickup Stop Change",
  "Drop-off Stop Change",
  "Transport Discontinuation",
  "Temporary Suspension",
];

const COMPLAINT_CATEGORIES = [
  "Vehicle Delay",
  "Missed Pickup",
  "Vehicle Cleanliness",
  "Safety Concern",
  "Driver Behaviour",
  "Route / Timing Issue",
];

function s(v: unknown, fallback = "—"): string {
  if (v === null || v === undefined || v === "") return fallback;
  return String(v);
}

export default function StudentTransport({ data, onUpdated, navigate }: StudentTransportProps) {
  const overview = (data.overview || {}) as Record<string, unknown>;
  const student = (data.student || {}) as Record<string, unknown>;
  const alloc = (data.allocation || null) as Record<string, unknown> | null;
  const route = (data.route || null) as Record<string, unknown> | null;
  const routes = (Array.isArray(data.available_routes) ? data.available_routes : []) as Record<string, unknown>[];
  const applications = (Array.isArray(data.applications) ? data.applications : []) as Record<string, unknown>[];
  const changeRequests = (Array.isArray(data.change_requests) ? data.change_requests : []) as Record<string, unknown>[];
  const complaints = (Array.isArray(data.complaints) ? data.complaints : []) as Record<string, unknown>[];
  const history = (Array.isArray(data.history) ? data.history : []) as Record<string, unknown>[];
  const feeAccount = (data.fee_account || {}) as Record<string, unknown>;
  const fees = (Array.isArray(feeAccount.fees) ? feeAccount.fees : []) as Record<string, unknown>[];
  const notifs = (Array.isArray(data.notifications) ? data.notifications : []) as Record<string, unknown>[];

  const [routeSearch, setRouteSearch] = useState("");
  const [expandedRoute, setExpandedRoute] = useState<string | null>(route ? s(route.id) : null);

  // Apply modal
  const [applyOpen, setApplyOpen] = useState(false);
  const [appRouteId, setAppRouteId] = useState<string>(s(routes[0]?.id, "R-04"));
  const selectedAppRoute = useMemo(() => routes.find((r) => s(r.id) === appRouteId) || routes[0], [routes, appRouteId]);
  const appStops = (Array.isArray(selectedAppRoute?.stops) ? selectedAppRoute.stops : []) as Record<string, unknown>[];
  const [appStop, setAppStop] = useState<string>(s(appStops[0]?.stop, ""));
  const [appStart, setAppStart] = useState("2026-12-28");
  const [appType, setAppType] = useState("Two-Way (Morning & Evening)");
  const [appNotes, setAppNotes] = useState("");

  // Change Request & Complaint forms
  const [chgType, setChgType] = useState(CHANGE_TYPES[1]);
  const [chgTarget, setChgTarget] = useState("");
  const [chgDate, setChgDate] = useState("2027-01-05");
  const [chgReason, setChgReason] = useState("");

  const [cmpCat, setCmpCat] = useState(COMPLAINT_CATEGORIES[0]);
  const [cmpRoute, setCmpRoute] = useState<string>(s(route?.id, "R-04"));
  const [cmpPrio, setCmpPrio] = useState("Normal");
  const [cmpDesc, setCmpDesc] = useState("");

  const [busy, setBusy] = useState(false);
  const [errMsg, setErrMsg] = useState("");

  const filteredRoutes = useMemo(() => {
    const q = routeSearch.trim().toLowerCase();
    if (!q) return routes;
    return routes.filter((r) => {
      const stopTxt = Array.isArray(r.stops) ? (r.stops as Record<string, unknown>[]).map((st) => `${st.stop} ${st.area}`).join(" ") : "";
      return `${r.id} ${r.route_name} ${r.start_point} ${r.stop} ${stopTxt}`.toLowerCase().includes(q);
    });
  }, [routes, routeSearch]);

  async function submitApplication(e: React.FormEvent) {
    e.preventDefault();
    setErrMsg("");
    setBusy(true);
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/transport/apply", {
        method: "POST",
        body: JSON.stringify({
          route_id: appRouteId,
          pickup_stop: appStop || s(appStops[0]?.stop),
          start_date: appStart,
          transport_type: appType,
          instructions: appNotes,
        }),
      });
      setApplyOpen(false);
      setAppNotes("");
      onUpdated(res.message || "Transport application submitted.");
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "Could not submit transport application.");
    } finally {
      setBusy(false);
    }
  }

  async function submitChangeRequest(e: React.FormEvent) {
    e.preventDefault();
    setErrMsg("");
    setBusy(true);
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/transport/change-request", {
        method: "POST",
        body: JSON.stringify({
          request_type: chgType,
          requested_change: chgTarget,
          reason: chgReason,
          effective_date: chgDate,
        }),
      });
      setChgTarget("");
      setChgReason("");
      onUpdated(res.message || "Route/stop change request submitted.");
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "Could not submit change request.");
    } finally {
      setBusy(false);
    }
  }

  async function submitComplaint(e: React.FormEvent) {
    e.preventDefault();
    setErrMsg("");
    setBusy(true);
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/transport/complaints", {
        method: "POST",
        body: JSON.stringify({ category: cmpCat, route_id: cmpRoute, description: cmpDesc, priority: cmpPrio }),
      });
      setCmpDesc("");
      onUpdated(res.message || "Transport complaint logged.");
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "Could not log complaint.");
    } finally {
      setBusy(false);
    }
  }

  const routeStops = (Array.isArray(route?.stops) ? route.stops : []) as Record<string, unknown>[];

  return (
    <div className="stack" style={{ gap: 18 }}>
      <div className="cms-page-head">
        <div>
          <h1 className="page-title">Transport Management</h1>
          <p className="text-muted" style={{ margin: "2px 0 0" }}>
            Published campus routes, assigned stop & vehicle timings, applications, Accountant transport fees & requests
          </p>
        </div>
        <div className="row" style={{ gap: 8 }}>
          <StatusBadge value={overview.status || "Not Enrolled"} />
          {!alloc && (
            <button type="button" className="btn btn-primary btn-sm" onClick={() => setApplyOpen(true)}>
              <Bus size={14} /> Apply for Transport
            </button>
          )}
        </div>
      </div>

      {errMsg && (
        <div className="alert alert-err" role="alert">
          <span>{errMsg}</span>
          <button type="button" className="btn btn-sm" onClick={() => setErrMsg("")}>Dismiss</button>
        </div>
      )}

      {/* A. Transport Overview */}
      <section className="kpi-grid">
        <KpiCard label="Transport Status" value={s(overview.status)} sub={`Year ${s(overview.academic_year)}`} tone={overview.status === "Active" ? "success" : "default"} icon={<Bus size={16} />} />
        <KpiCard label="Assigned Route" value={route ? s(route.id) : "None"} sub={route ? s(route.route_name) : "Apply from routes below"} icon={<MapPin size={16} />} />
        <KpiCard label="Pickup Stop" value={s(overview.pickup_stop)} sub={`Drop: ${s(alloc?.drop_stop, "Main Campus")}`} icon={<MapPin size={16} />} />
        <KpiCard label="Next Pickup Time" value={s(overview.next_pickup_time)} sub={route ? `Drop ${s(route.drop)}` : "—"} icon={<Clock size={16} />} />
        <KpiCard label="Transport Fee" value={s(overview.fee_status)} sub={`Due: ${fmtMoney(Number(feeAccount.outstanding ?? 0))}`} tone={Number(feeAccount.outstanding ?? 0) > 0 ? "danger" : "success"} icon={<Wallet size={16} />} />
      </section>

      {/* B & D. My Transport Details & Visual Route Timeline */}
      {alloc && route ? (
        <div className="grid-2">
          <SectionCard title="My Transport Allocation Details" subtitle="Verified allocation managed by Transport In-charge">
            <div className="kv-grid">
              <div><div className="kv-key">Student</div><div className="kv-val">{s(student.name)} ({s(student.roll_no)})</div></div>
              <div><div className="kv-key">Course / Sem</div><div className="kv-val">{s(student.course)} · {s(student.year_semester)}</div></div>
              <div><div className="kv-key">Allocation / App ID</div><div className="kv-val">{s(alloc.id)} · {s(alloc.application_id)}</div></div>
              <div><div className="kv-key">Route</div><div className="kv-val">{s(route.id)} – {s(route.route_name)}</div></div>
              <div><div className="kv-key">Pickup Stop & Time</div><div className="kv-val">{s(alloc.stop)} · {s(alloc.pickup_time)}</div></div>
              <div><div className="kv-key">Drop Stop & Time</div><div className="kv-val">{s(alloc.drop_stop)} · {s(alloc.drop_time)}</div></div>
              <div><div className="kv-key">Vehicle & Type</div><div className="kv-val">{s(route.bus_no)} · {s(route.vehicle_type)}</div></div>
              <div><div className="kv-key">Driver & Contact</div><div className="kv-val">{s(route.driver)} · {s(route.driver_contact)}</div></div>
              <div><div className="kv-key">Validity Period</div><div className="kv-val">{s(alloc.start_date)} to {s(alloc.end_date)}</div></div>
              <div><div className="kv-key">Status</div><div className="kv-val"><StatusBadge value={alloc.status} /></div></div>
            </div>
          </SectionCard>

          <SectionCard title="Route Stop Timeline" subtitle={`${s(route.start_point)} → ${s(route.destination)}`}>
            <div className="stack" style={{ gap: 8 }}>
              {routeStops.map((st, idx) => {
                const isMine = s(st.stop) === s(alloc.stop);
                return (
                  <div
                    key={idx}
                    className="list-item"
                    style={{
                      background: isMine ? "#ECFDF5" : "var(--color-bg)",
                      borderColor: isMine ? "var(--color-success)" : "var(--color-border)",
                    }}
                  >
                    <div>
                      <strong>{idx + 1}. {s(st.stop)} {isMine && <span className="pill ok" style={{ marginLeft: 6 }}>Your Stop</span>}</strong>
                      <div className="text-muted" style={{ fontSize: 12 }}>Area: {s(st.area)}</div>
                    </div>
                    <span className="badge tabular">Pickup {s(st.pickup)} · Drop {s(st.drop)}</span>
                  </div>
                );
              })}
            </div>
          </SectionCard>
        </div>
      ) : (
        <SectionCard title="No Active Transport Allocation" subtitle="Select any published route below to apply">
          <p className="text-muted" style={{ marginTop: 0 }}>You are not currently enrolled in campus transport.</p>
          <button type="button" className="btn btn-primary btn-sm" onClick={() => setApplyOpen(true)}>
            <Bus size={14} /> Apply for Transport
          </button>
        </SectionCard>
      )}

      {/* C. Published Routes & Stops */}
      <SectionCard
        title={`Available Routes & Stops (${filteredRoutes.length})`}
        subtitle="Published by Transport In-charge; expand any route to inspect stop timings and seat availability"
        action={
          <div className="cms-search-box" style={{ display: "flex", width: 230 }}>
            <Search size={14} />
            <input type="search" value={routeSearch} onChange={(e) => setRouteSearch(e.target.value)} placeholder="Search route, area, stop..." />
          </div>
        }
      >
        <div className="stack" style={{ gap: 10 }}>
          {filteredRoutes.map((r) => {
            const rid = s(r.id);
            const open = expandedRoute === rid;
            const seatsLeft = Math.max(0, Number(r.capacity ?? 0) - Number(r.occupied ?? 0));
            const stops = Array.isArray(r.stops) ? (r.stops as Record<string, unknown>[]) : [];
            return (
              <div key={rid} className="card" style={{ padding: 14, background: "var(--color-bg)" }}>
                <div className="row" style={{ flexWrap: "wrap", gap: 8 }}>
                  <div>
                    <strong>{rid} · {s(r.route_name)}</strong>
                    <div className="text-muted" style={{ fontSize: 12 }}>
                      {s(r.start_point)} → {s(r.destination)} · {s(r.vehicle_type)} · Pickup from {s(r.pickup)}
                    </div>
                  </div>
                  <div className="row" style={{ gap: 8 }}>
                    <span className="badge tabular">{seatsLeft} seats left</span>
                    <StatusBadge value={r.status || "Published"} />
                    <button type="button" className="btn btn-sm btn-outline" onClick={() => setExpandedRoute(open ? null : rid)}>
                      {open ? "Hide Stops" : "View Stops"}
                    </button>
                    {!alloc && seatsLeft > 0 && (
                      <button
                        type="button"
                        className="btn btn-sm btn-primary"
                        onClick={() => {
                          setAppRouteId(rid);
                          setAppStop(s(stops[0]?.stop, ""));
                          setApplyOpen(true);
                        }}
                      >
                        Apply
                      </button>
                    )}
                  </div>
                </div>
                {open && stops.length > 0 && (
                  <div className="table-wrap" style={{ marginTop: 10, background: "var(--color-surface)", borderRadius: 8 }}>
                    <table>
                      <thead>
                        <tr><th>Stop Name</th><th>Area</th><th>Pickup</th><th>Drop-off</th></tr>
                      </thead>
                      <tbody>
                        {stops.map((st, i) => (
                          <tr key={i}>
                            <td><strong>{s(st.stop)}</strong></td>
                            <td>{s(st.area)}</td>
                            <td className="tabular">{s(st.pickup)}</td>
                            <td className="tabular">{s(st.drop)}</td>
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
      </SectionCard>

      {/* F & E. Transport Fee Ledger (Accountant) & Applications */}
      <div className="grid-2">
        <SectionCard
          title="Transport Fees & Payment History"
          subtitle="Synced with the central Accountant module"
          action={
            <button type="button" className="btn btn-sm btn-primary" onClick={() => navigate("Fees and Payments")}>
              <CreditCard size={13} /> Pay / Receipts
            </button>
          }
        >
          <div className="kv-grid" style={{ marginBottom: 12 }}>
            <div><div className="kv-key">Total Transport Fee</div><div className="kv-val tabular">{fmtMoney(Number(feeAccount.total ?? 0))}</div></div>
            <div><div className="kv-key">Paid</div><div className="kv-val tabular">{fmtMoney(Number(feeAccount.paid ?? 0))}</div></div>
            <div><div className="kv-key">Outstanding</div><div className="kv-val tabular" style={{ color: Number(feeAccount.outstanding ?? 0) > 0 ? "var(--color-danger)" : "var(--color-success)" }}>{fmtMoney(Number(feeAccount.outstanding ?? 0))}</div></div>
          </div>
          {fees.map((f) => (
            <div key={s(f.id)} className="list-item" style={{ padding: "8px 10px" }}>
              <span>{s(f.head)} (Due {s(f.due_date)})</span>
              <StatusBadge value={f.status} />
            </div>
          ))}
        </SectionCard>

        <SectionCard title={`Transport Applications (${applications.length})`} subtitle="Staff-reviewed onboarding workflow">
          {applications.length === 0 ? (
            <p className="text-muted" style={{ margin: 0 }}>No applications recorded.</p>
          ) : (
            <div className="stack" style={{ gap: 8 }}>
              {applications.map((a) => (
                <div key={s(a.id)} className="list-item" style={{ flexDirection: "column", alignItems: "stretch", gap: 4 }}>
                  <div className="row">
                    <strong>{s(a.id)} · Route {s(a.route_id)} ({s(a.pickup_stop)})</strong>
                    <StatusBadge value={a.status} />
                  </div>
                  <div className="text-muted" style={{ fontSize: 12 }}>{s(a.remarks)}</div>
                </div>
              ))}
            </div>
          )}
        </SectionCard>
      </div>

      {/* G & H. Route/Stop Change Requests + Complaints */}
      <div className="grid-2">
        <SectionCard title={`Route / Stop Change Requests (${changeRequests.length})`} subtitle="Requires Transport In-charge approval">
          <form onSubmit={submitChangeRequest} className="stack" style={{ gap: 8, marginBottom: 12 }}>
            <div className="form-grid">
              <div className="field">
                <label>Request Type</label>
                <select value={chgType} onChange={(e) => setChgType(e.target.value)}>
                  {CHANGE_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
                </select>
              </div>
              <div className="field">
                <label>Requested Stop / Route</label>
                <input value={chgTarget} onChange={(e) => setChgTarget(e.target.value)} placeholder="e.g. Miyapur Metro or Route R-11" required />
              </div>
              <div className="field">
                <label>Effective Date</label>
                <input type="date" value={chgDate} onChange={(e) => setChgDate(e.target.value)} required />
              </div>
            </div>
            <div className="row" style={{ gap: 8 }}>
              <input value={chgReason} onChange={(e) => setChgReason(e.target.value)} placeholder="Reason for change (min 8 chars)..." style={{ flex: 1, height: 34, padding: "0 10px", borderRadius: 8, border: "1px solid var(--color-border)" }} required />
              <button type="submit" className="btn btn-sm btn-primary" disabled={busy || !alloc}>
                <RefreshCw size={13} /> Submit
              </button>
            </div>
          </form>

          {changeRequests.map((cr) => (
            <div key={s(cr.id)} className="list-item" style={{ padding: "8px 10px" }}>
              <span><strong>{s(cr.id)}</strong> · {s(cr.request_type)} → {s(cr.requested_change)}</span>
              <StatusBadge value={cr.status} />
            </div>
          ))}
        </SectionCard>

        <SectionCard title={`Transport Complaints (${complaints.length})`} subtitle="Routed to Transport Cell">
          <form onSubmit={submitComplaint} className="stack" style={{ gap: 8, marginBottom: 12 }}>
            <div className="form-grid">
              <div className="field">
                <label>Category</label>
                <select value={cmpCat} onChange={(e) => setCmpCat(e.target.value)}>
                  {COMPLAINT_CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
              <div className="field">
                <label>Route</label>
                <select value={cmpRoute} onChange={(e) => setCmpRoute(e.target.value)}>
                  {routes.map((r) => <option key={s(r.id)} value={s(r.id)}>{s(r.id)}</option>)}
                </select>
              </div>
              <div className="field">
                <label>Priority</label>
                <select value={cmpPrio} onChange={(e) => setCmpPrio(e.target.value)}>
                  <option value="Normal">Normal</option>
                  <option value="High">High</option>
                </select>
              </div>
            </div>
            <div className="row" style={{ gap: 8 }}>
              <input value={cmpDesc} onChange={(e) => setCmpDesc(e.target.value)} placeholder="Describe issue (min 10 chars)..." style={{ flex: 1, height: 34, padding: "0 10px", borderRadius: 8, border: "1px solid var(--color-border)" }} required />
              <button type="submit" className="btn btn-sm btn-primary" disabled={busy}>
                <AlertTriangle size={13} /> Report
              </button>
            </div>
          </form>

          {complaints.map((cm) => (
            <div key={s(cm.id)} className="list-item" style={{ padding: "8px 10px" }}>
              <span><strong>{s(cm.id)}</strong> · {s(cm.category)}: {s(cm.staff_response)}</span>
              <StatusBadge value={cm.status} />
            </div>
          ))}
        </SectionCard>
      </div>

      {/* I & J. Notifications & Previous History */}
      <div className="grid-2">
        <SectionCard title={`Transport Notifications (${notifs.length})`} subtitle="Live updates from Transport In-charge & Accounts">
          {notifs.length === 0 ? (
            <p className="text-muted" style={{ margin: 0 }}>No transport alerts yet.</p>
          ) : (
            <div className="stack" style={{ gap: 6 }}>
              {notifs.map((n, i) => (
                <div key={s(n.id, String(i))} className="list-item">
                  <div>
                    <strong style={{ fontSize: 13 }}><Bell size={12} /> {s(n.title)}</strong>
                    <div className="text-muted" style={{ fontSize: 12 }}>{s(n.message)}</div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </SectionCard>

        <SectionCard title="Transport History (Read-Only)" subtitle="Previous academic-year allocations">
          {history.map((h) => (
            <div key={s(h.id)} className="list-item">
              <div>
                <strong>{s(h.academic_year)} · {s(h.route)}</strong>
                <div className="text-muted" style={{ fontSize: 12 }}>Stop: {s(h.pickup_stop)} · {s(h.period)}</div>
              </div>
              <StatusBadge value={h.status} />
            </div>
          ))}
        </SectionCard>
      </div>

      {/* Apply for Transport Modal */}
      <Modal open={applyOpen} title="Apply for College Transport" onClose={() => setApplyOpen(false)}>
        <form onSubmit={submitApplication} className="stack">
          <div className="kv-grid">
            <div><div className="kv-key">Student</div><div className="kv-val">{s(student.name)} ({s(student.roll_no)})</div></div>
            <div><div className="kv-key">Academic Year</div><div className="kv-val">{s(student.academic_year)}</div></div>
          </div>
          <div className="form-grid">
            <div className="field">
              <label>Preferred Route</label>
              <select
                value={appRouteId}
                onChange={(e) => {
                  const rid = e.target.value;
                  setAppRouteId(rid);
                  const r = routes.find((x) => s(x.id) === rid);
                  const st = Array.isArray(r?.stops) ? (r.stops as Record<string, unknown>[])[0] : null;
                  setAppStop(s(st?.stop, ""));
                }}
              >
                {routes.map((r) => <option key={s(r.id)} value={s(r.id)}>{s(r.id)} – {s(r.route_name)}</option>)}
              </select>
            </div>
            <div className="field">
              <label>Preferred Pickup Stop</label>
              <select value={appStop} onChange={(e) => setAppStop(e.target.value)}>
                {appStops.map((st, idx) => <option key={idx} value={s(st.stop)}>{s(st.stop)} ({s(st.pickup)})</option>)}
              </select>
            </div>
            <div className="field">
              <label>Start Date</label>
              <input type="date" value={appStart} onChange={(e) => setAppStart(e.target.value)} required />
            </div>
            <div className="field">
              <label>Transport Type</label>
              <select value={appType} onChange={(e) => setAppType(e.target.value)}>
                <option value="Two-Way (Morning & Evening)">Two-Way (Morning & Evening)</option>
                <option value="One-Way Morning">One-Way Morning</option>
              </select>
            </div>
          </div>
          <div className="field">
            <label>Additional Notes</label>
            <input value={appNotes} onChange={(e) => setAppNotes(e.target.value)} placeholder="Optional landmark details..." />
          </div>
          <div className="row" style={{ justifyContent: "flex-end" }}>
            <button type="button" className="btn btn-sm" onClick={() => setApplyOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-sm btn-primary" disabled={busy}>
              <CheckCircle2 size={13} /> Submit Application
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
