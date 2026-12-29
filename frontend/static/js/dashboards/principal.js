/* Principal Dashboard — Vanilla JS module renderer (zero React/Next.js)
 * Reuses CMS design tokens & classes from main.css and calls live Django-Bolt APIs.
 */
(function () {
  function inr(n) {
    return "₹" + Number(n || 0).toLocaleString("en-IN");
  }

  function donut(pct, color, label, sub) {
    var clamped = Math.max(0, Math.min(100, Number(pct) || 0));
    var r = 34, c = 2 * Math.PI * r, off = c * (1 - clamped / 100);
    return (
      "<div class='card' style='display:flex;align-items:center;gap:14px;padding:16px;'>" +
      "<svg width='80' height='80' viewBox='0 0 80 80' style='flex-shrink:0;'>" +
      "<circle cx='40' cy='40' r='" + r + "' fill='none' stroke='var(--color-border)' stroke-width='9'/>" +
      "<circle cx='40' cy='40' r='" + r + "' fill='none' stroke='" + color + "' stroke-width='9' stroke-linecap='round' " +
      "stroke-dasharray='" + c.toFixed(1) + "' stroke-dashoffset='" + off.toFixed(1) + "' transform='rotate(-90 40 40)'/>" +
      "<text x='40' y='44' text-anchor='middle' font-size='14' font-weight='700' fill='var(--color-text)'>" + clamped.toFixed(0) + "%</text>" +
      "</svg>" +
      "<div><div style='font-weight:600;font-size:14px;'>" + label + "</div>" +
      "<div class='text-muted' style='font-size:12px;margin-top:2px;'>" + sub + "</div></div></div>"
    );
  }

  function downloadCsv(filename, rows) {
    if (!rows || !rows.length) return;
    var keys = Object.keys(rows[0]).filter(function (k) { return typeof rows[0][k] !== "object" || rows[0][k] === null; });
    var csv = [keys.join(",")].concat(rows.map(function (r) {
      return keys.map(function (k) {
        return '"' + String(r[k] == null ? "" : r[k]).replace(/"/g, '""') + '"';
      }).join(",");
    })).join("\n");
    var a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8;" }));
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  function statusPill(val, ctx) {
    var s = String(val || "").toLowerCase();
    var cls = s.indexOf("on track") >= 0 ? "ok" : s.indexOf("critical") >= 0 ? "err" : s.indexOf("attention") >= 0 || s.indexOf("returned") >= 0 ? "warn" : ctx.statusClass(val);
    return "<span class='pill " + cls + "'>" + ctx.esc(val) + "</span>";
  }

  function tableHtml(title, rows, cols, ctx, extraAction, rowActionFn) {
    if (!rows || !rows.length) {
      return "<section class='card'><div class='row' style='margin-bottom:6px;'><h2 class='section-title'>" +
        ctx.esc(title) + "</h2>" + (extraAction || "") + "</div><p class='text-muted' style='margin:0;'>No records available.</p></section>";
    }
    var head = cols.map(function (c) { return "<th>" + ctx.esc(c.label) + "</th>"; }).join("") + (rowActionFn ? "<th>Actions</th>" : "");
    var body = rows.map(function (r) {
      return "<tr data-searchable='1'>" + cols.map(function (c) {
        var val = typeof c.render === "function" ? c.render(r) : r[c.key];
        if (c.badge) return "<td>" + statusPill(val, ctx) + "</td>";
        if (c.money) return "<td class='tabular'>" + inr(val) + "</td>";
        return "<td>" + ctx.esc(val) + "</td>";
      }).join("") + (rowActionFn ? "<td style='white-space:nowrap;'>" + rowActionFn(r) + "</td>" : "") + "</tr>";
    }).join("");
    return "<section class='card'><div class='row' style='margin-bottom:12px;'><div class='row' style='gap:8px;'>" +
      "<h2 class='section-title'>" + ctx.esc(title) + "</h2><span class='badge tabular'>" + rows.length + " records</span></div>" +
      (extraAction || "") + "</div><div class='table-wrap'><table><thead><tr>" + head + "</tr></thead><tbody>" + body + "</tbody></table></div></section>";
  }

  function header(mod, desc, rightHtml, ctx) {
    return "<div class='cms-page-head'><div><h1 class='page-title'>" + ctx.esc(mod) +
      "</h1><p class='text-muted' style='margin:2px 0 0;'>" + ctx.esc(desc) + "</p></div>" +
      "<div class='row' style='gap:8px;'>" + (rightHtml || "") + "</div></div>";
  }

  function kpi(label, val, sub, navMod, ctx) {
    var tag = navMod ? "button type='button' data-nav='" + ctx.esc(navMod) + "'" : "div";
    var end = navMod ? "button" : "div";
    return "<" + tag + " class='kpi-card'><div class='kpi-top'><span class='kpi-label'>" + ctx.esc(label) +
      "</span></div><div class='kpi-value tabular'>" + ctx.esc(val) + "</div>" +
      (sub ? "<div class='kpi-sub'>" + ctx.esc(sub) + "</div>" : "") + "</" + end + ">";
  }

  async function apiCall(url, method, body, ctx, okMsg) {
    try {
      var res = await window.cmsApi.fetch(url, {
        method: method || "POST",
        body: body !== undefined ? JSON.stringify(body) : undefined,
      });
      if (res && (res.ok === false || res.error)) throw new Error(res.error || "Operation failed");
      ctx.closeModal();
      ctx.showToast(okMsg || "Updated successfully.");
      await ctx.refresh();
    } catch (e) {
      ctx.showToast(e.message || "Request failed");
    }
  }

  function openFormModal(title, fieldsHtml, onSubmit, submitLabel, ctx) {
    ctx.openModal(title,
      "<form id='prModalForm' class='stack' style='gap:12px;'>" + fieldsHtml +
      "<div class='row' style='justify-content:flex-end;gap:8px;'>" +
      "<button type='button' class='btn' id='prModalCancel'>Cancel</button>" +
      "<button type='submit' class='btn btn-primary' id='prModalSubmit'>" + ctx.esc(submitLabel || "Submit") + "</button></div></form>");
    document.getElementById("prModalCancel").onclick = ctx.closeModal;
    document.getElementById("prModalForm").onsubmit = async function (e) {
      e.preventDefault();
      var btn = document.getElementById("prModalSubmit");
      btn.disabled = true;
      btn.textContent = "Saving...";
      try { await onSubmit(new FormData(e.target)); }
      finally { btn.disabled = false; btn.textContent = submitLabel || "Submit"; }
    };
  }

  window.cmsModuleRenderer = function (mod, payload, ctx) {
    var kpis = payload.kpis || {};
    var inst = payload.institution || {};
    var areas = payload.area_health || [];
    var depts = payload.departments || [];
    var courses = payload.courses || [];
    var subjects = payload.subjects || [];
    var budgets = payload.budget_requests || [];
    var certs = payload.certificates || [];
    var leaves = payload.leave_requests || [];
    var concessions = payload.concessions || [];
    var expenses = payload.expenses || [];
    var payroll = payload.payroll || [];
    var exams = payload.exams || [];
    var results = payload.results || [];
    var incidents = payload.exam_incidents || [];
    var naacEv = payload.naac_evidence || [];
    var transport = payload.transport_routes || [];
    var hostel = payload.hostel_blocks || [];
    var circulars = payload.circulars || [];
    var audit = payload.audit_logs || [];
    var c = ctx.container;

    function openCircularModal() {
      openFormModal("Issue Institutional Circular",
        "<div class='field'><label>Circular Title</label><input name='title' placeholder='e.g. Semester Exam Schedule Approved' required /></div>" +
        "<div class='form-grid'><div class='field'><label>Target Audience</label><select name='audience'>" +
        "<option value='all'>Entire Institution</option><option value='student'>Students</option>" +
        "<option value='faculty'>Faculty</option><option value='hod'>HODs</option>" +
        "<option value='parent'>Parents</option><option value='exam_controller'>Examination Cell</option></select></div>" +
        "<div class='field'><label>Priority</label><select name='priority'><option>Normal</option><option>High</option><option>Urgent</option></select></div></div>" +
        "<div class='field'><label>Message</label><textarea name='message' required placeholder='Write official notice...'></textarea></div>",
        function (fd) {
          return apiCall("/api/principal/circulars", "POST", {
            title: fd.get("title"), message: fd.get("message"),
            audience: fd.get("audience"), priority: fd.get("priority"),
          }, ctx, "Circular published.");
        }, "Publish Circular", ctx);
    }

    function openReturnResultsModal() {
      openFormModal("Return Results for Correction",
        "<div class='field'><label>Semester (optional — leave blank for all unpublished)</label><input name='semester' type='number' min='1' max='8' /></div>" +
        "<div class='field'><label>Correction Remarks (min 5 chars)</label><textarea name='remarks' minlength='5' required placeholder='Explain corrections required by Examination Controller...'></textarea></div>",
        function (fd) {
          var body = { remarks: fd.get("remarks") };
          if (fd.get("semester")) body.semester = Number(fd.get("semester"));
          return apiCall("/api/principal/results/return", "POST", body, ctx, "Results returned to Examination Controller.");
        }, "Return for Correction", ctx);
    }

    function openResolveIncidentModal(id) {
      openFormModal("Resolve Examination Incident — " + id,
        "<div class='field'><label>Status</label><select name='status'><option>Resolved</option><option>Closed</option><option>Under Investigation</option></select></div>" +
        "<div class='field'><label>Resolution Details (min 5 chars)</label><textarea name='resolution' minlength='5' required placeholder='Describe action taken...'></textarea></div>",
        function (fd) {
          return apiCall("/api/principal/incidents/" + id + "/resolve", "POST", {
            status: fd.get("status"), resolution: fd.get("resolution"),
          }, ctx, "Incident " + id + " updated.");
        }, "Save Resolution", ctx);
    }

    function wireApprovals() {
      c.querySelectorAll("[data-bud-dec]").forEach(function (b) {
        b.onclick = function () {
          apiCall("/api/principal/budget-requests/" + b.dataset.budId + "/decide", "POST", { decision: b.dataset.budDec }, ctx, "Budget request " + b.dataset.budDec + ".");
        };
      });
      c.querySelectorAll("[data-cert-dec]").forEach(function (b) {
        b.onclick = function () {
          apiCall("/api/principal/certificates/" + b.dataset.certStu + "/" + b.dataset.certId + "/decide", "POST", { decision: b.dataset.certDec }, ctx, "Certificate " + b.dataset.certDec + ".");
        };
      });
      c.querySelectorAll("[data-lv-dec]").forEach(function (b) {
        b.onclick = function () {
          apiCall("/api/principal/leave-requests/" + b.dataset.lvId + "/decide", "POST", { decision: b.dataset.lvDec, remarks: "Reviewed by Principal" }, ctx, "Leave request " + b.dataset.lvDec + ".");
        };
      });
      c.querySelectorAll("[data-con-dec]").forEach(function (b) {
        b.onclick = function () {
          apiCall("/api/principal/concessions/" + b.dataset.conId + "/decide", "POST", { decision: b.dataset.conDec, remarks: "Reviewed by Principal" }, ctx, "Concession " + b.dataset.conDec + ".");
        };
      });
      c.querySelectorAll("[data-inc-res]").forEach(function (b) {
        b.onclick = function () { openResolveIncidentModal(b.dataset.incRes); };
      });
    }

    function bindNav() {
      c.querySelectorAll("[data-nav]").forEach(function (el) { el.onclick = function () { ctx.navigate(el.dataset.nav); }; });
    }

    // ---- 1. PRINCIPAL OVERVIEW ----
    if (mod === "Principal Overview") {
      var pendRes = results.filter(function (r) { return String(r.status).toLowerCase() !== "published"; }).length;
      c.innerHTML =
        "<section class='pr-hero'><div class='row'>" +
        "<div><h1 class='page-title'>Welcome back, Principal</h1>" +
        "<p class='pr-hero-sub'>" + ctx.esc(inst.name || "Institution") + " · Academic Year " + ctx.esc(inst.academic_year || "2026-27") + "</p></div>" +
        "<span class='pr-hero-badge " + (Number(kpis.open_incidents || 0) > 0 ? "warn" : "") + "'>" +
        (Number(kpis.open_incidents || 0) > 0 ? kpis.open_incidents + " Open Incident(s)" : "Operations Normal") + "</span></div>" +
        "<div class='pr-hero-actions'>" +
        "<button type='button' class='pr-hero-btn accent' id='qaCircular'>Issue Circular</button>" +
        "<button type='button' class='pr-hero-btn' id='qaPubResults'>Approve & Publish Results</button>" +
        "<button type='button' class='pr-hero-btn' id='qaRetResults'>Return Results</button>" +
        "<button type='button' class='pr-hero-btn' data-nav='Approvals'>Pending Approvals (" + (kpis.pending_approvals || 0) + ")</button>" +
        "<button type='button' class='pr-hero-btn' data-nav='Reports'>Generate Reports</button></div></section>" +
        "<section class='kpi-grid pr-kpi-grid'>" +
        kpi("Total Students", kpis.total_students || 0, "Active enrollment", "Academics", ctx) +
        kpi("Faculty Members", kpis.total_faculty || 0, "Teaching staff", "Departments", ctx) +
        kpi("Departments", kpis.departments || 0, (kpis.programmes || 0) + " programmes", "Departments", ctx) +
        kpi("Fee Collection", inr(kpis.fee_collection || 0), (kpis.collection_pct || 0) + "% collected", "Finance", ctx) +
        kpi("Avg Attendance", (kpis.avg_attendance_pct || 0) + "%", "Institution-wide", "Academics", ctx) +
        kpi("Results Awaiting", pendRes, "Approval queue", "Examinations", ctx) +
        kpi("Pending Approvals", kpis.pending_approvals || 0, "Budgets & certificates", "Approvals", ctx) +
        kpi("Open Incidents", kpis.open_incidents || 0, "Examination cell", "Examinations", ctx) +
        "</section>" +
        "<section class='grid-3'>" +
        donut(kpis.avg_attendance_pct || 0, "var(--color-primary)", "Student Attendance", "Institutional average") +
        donut(kpis.collection_pct || 0, "var(--color-success)", "Fee Collection", inr(kpis.fee_collection || 0) + " collected") +
        donut(kpis.naac_progress_pct || 0, "var(--color-accent)", "NAAC Evidence Verified", naacEv.length + " total record(s)") +
        "</section>" +
        "<section class='grid-2'>" +
        tableHtml("Institutional Performance Overview", areas, [
          { key: "area", label: "Area" }, { key: "summary", label: "Summary" }, { key: "status", label: "Status", badge: true },
        ], ctx) +
        tableHtml("Recent Institutional Activity", audit.slice(0, 8), [
          { key: "actor", label: "Actor" }, { key: "action", label: "Action" }, { key: "at", label: "Time" },
        ], ctx) +
        "</section>";

      document.getElementById("qaCircular").onclick = openCircularModal;
      document.getElementById("qaRetResults").onclick = openReturnResultsModal;
      document.getElementById("qaPubResults").onclick = function () {
        if (confirm("Approve and publish pending semester results to Students & Parents?")) {
          apiCall("/api/principal/results/publish", "POST", {}, ctx, "Results approved & published.");
        }
      };
      bindNav();
      return;
    }

    // ---- 2. INSTITUTION PERFORMANCE ----
    if (mod === "Institution Performance") {
      c.innerHTML = header(mod, "Operational health across academics, exams, finance, hostel, transport, and NAAC.", "", ctx) +
        "<section class='grid-3'>" +
        donut(kpis.hostel_occupancy_pct || 0, "var(--color-primary)", "Hostel Occupancy", hostel.length + " block(s)") +
        donut(kpis.transport_occupancy_pct || 0, "var(--color-accent)", "Transport Occupancy", transport.length + " route(s)") +
        donut(kpis.naac_progress_pct || 0, "var(--color-success)", "NAAC Progress", naacEv.length + " evidence record(s)") +
        "</section>" +
        tableHtml("Operational Areas", areas, [
          { key: "area", label: "Operational Area" }, { key: "summary", label: "Key Metric" }, { key: "status", label: "Health", badge: true },
        ], ctx) +
        tableHtml("Hostel Blocks", hostel, [{ key: "name", label: "Block" }, { key: "total_beds", label: "Beds" }, { key: "occupied_beds", label: "Occupied" }], ctx) +
        tableHtml("Transport Routes", transport, [{ key: "name", label: "Route" }, { key: "capacity", label: "Capacity" }, { key: "occupied", label: "Used" }], ctx);
      return;
    }

    // ---- 3. ACADEMICS ----
    if (mod === "Academics") {
      c.innerHTML = header(mod, "Read-only monitoring of courses, subjects, attendance, and NAAC evidence (managed by Academic Admin).", "", ctx) +
        "<section class='kpi-grid'>" +
        kpi("Students", kpis.total_students || 0, "", null, ctx) +
        kpi("Faculty", kpis.total_faculty || 0, "", null, ctx) +
        kpi("Courses", courses.length, "", null, ctx) +
        kpi("Subjects", subjects.length, "", null, ctx) +
        kpi("Avg Attendance", (kpis.avg_attendance_pct || 0) + "%", "", null, ctx) +
        "</section>" +
        tableHtml("Active Programmes / Courses", courses, [{ key: "code", label: "Code" }, { key: "name", label: "Course" }, { key: "duration", label: "Duration" }], ctx) +
        tableHtml("Subjects", subjects, [{ key: "code", label: "Code" }, { key: "name", label: "Subject" }, { key: "semester", label: "Sem" }, { key: "credits", label: "Credits" }], ctx) +
        tableHtml("NAAC Evidence Status", naacEv, [{ key: "id", label: "ID" }, { key: "criterion", label: "Criterion" }, { key: "title", label: "Title" }, { key: "status", label: "Status", badge: true }], ctx);
      return;
    }

    // ---- 4. EXAMINATIONS ----
    if (mod === "Examinations") {
      c.innerHTML = header(mod, "Review processed results (approve or return with mandatory remarks) and resolve incidents.",
        "<button type='button' class='btn btn-sm btn-outline' id='btnRetRes'>Return for Correction</button>" +
        "<button type='button' class='btn btn-sm btn-primary' id='btnPubRes'>Approve & Publish Results</button>", ctx) +
        tableHtml("Semester Results Review", results, [
          { key: "student_id", label: "Student" }, { key: "semester", label: "Sem" },
          { key: "sgpa", label: "SGPA" }, { key: "cgpa", label: "CGPA" },
          { key: "backlogs", label: "Backlogs" }, { key: "status", label: "Status", badge: true },
        ], ctx) +
        tableHtml("Examination Incidents", incidents, [
          { key: "id", label: "ID" }, { key: "exam_id", label: "Exam" }, { key: "room_id", label: "Room" },
          { key: "summary", label: "Summary" }, { key: "status", label: "Status", badge: true },
        ], ctx, null, function (r) {
          return "<button type='button' class='btn btn-sm btn-outline' data-inc-res='" + ctx.esc(r.id) + "'>Resolve</button>";
        }) +
        tableHtml("Scheduled Examinations", exams, [
          { key: "id", label: "ID" }, { key: "name", label: "Exam" }, { key: "subject_code", label: "Subject" },
          { key: "date", label: "Date" }, { key: "hall_ticket", label: "Hall Ticket", badge: true }, { key: "status", label: "Status", badge: true },
        ], ctx);
      document.getElementById("btnRetRes").onclick = openReturnResultsModal;
      document.getElementById("btnPubRes").onclick = function () {
        if (confirm("Approve and publish results to Students & Parents?")) {
          apiCall("/api/principal/results/publish", "POST", {}, ctx, "Results published.");
        }
      };
      wireApprovals();
      return;
    }

    // ---- 5. FINANCE ----
    if (mod === "Finance") {
      var expTot = expenses.reduce(function (a, b) { return a + Number(b.amount || 0); }, 0);
      var payTot = payroll.reduce(function (a, b) { return a + Number(b.gross || 0); }, 0);
      c.innerHTML = header(mod, "Financial oversight across fee collections, budgets, expenses, payroll, and concessions.", "", ctx) +
        "<section class='kpi-grid'>" +
        kpi("Collected", inr(kpis.fee_collection || 0), (kpis.collection_pct || 0) + "%", null, ctx) +
        kpi("Outstanding Dues", inr(kpis.fee_dues || 0), "", null, ctx) +
        kpi("Total Expenses", inr(expTot), expenses.length + " record(s)", null, ctx) +
        kpi("Total Payroll", inr(payTot), payroll.length + " record(s)", null, ctx) +
        "</section>" +
        tableHtml("Department Budget Requests", budgets, [
          { key: "id", label: "ID" }, { key: "department", label: "Department" }, { key: "title", label: "Title" },
          { key: "amount", label: "Amount", money: true }, { key: "status", label: "Status", badge: true },
        ], ctx, null, function (r) {
          if (String(r.status).toLowerCase() !== "pending") return "<span class='text-muted'>—</span>";
          return "<button type='button' class='btn btn-sm btn-primary' data-bud-id='" + ctx.esc(r.id) + "' data-bud-dec='Approved'>Approve</button> " +
            "<button type='button' class='btn btn-sm btn-danger' data-bud-id='" + ctx.esc(r.id) + "' data-bud-dec='Rejected'>Reject</button>";
        }) +
        tableHtml("Fee Concessions / Welfare Cases", concessions, [
          { key: "id", label: "ID" }, { key: "student_id", label: "Student" }, { key: "type", label: "Type" },
          { key: "amount", label: "Amount", money: true }, { key: "status", label: "Status", badge: true },
        ], ctx, null, function (r) {
          return "<button type='button' class='btn btn-sm btn-primary' data-con-id='" + ctx.esc(r.id) + "' data-con-dec='Approved'>Approve</button> " +
            "<button type='button' class='btn btn-sm btn-danger' data-con-id='" + ctx.esc(r.id) + "' data-con-dec='Rejected'>Reject</button>";
        }) +
        tableHtml("Recent Expenses", expenses.slice(0, 10), [
          { key: "id", label: "ID" }, { key: "category", label: "Category" }, { key: "title", label: "Title" }, { key: "amount", label: "Amount", money: true },
        ], ctx);
      wireApprovals();
      return;
    }

    // ---- 6. DEPARTMENTS ----
    if (mod === "Departments") {
      c.innerHTML = header(mod, "Active academic and administrative departments with detail view.", "", ctx) +
        tableHtml("Departments", depts, [
          { key: "code", label: "Code" }, { key: "name", label: "Department" }, { key: "hod", label: "HOD" },
        ], ctx, null, function (r) {
          return "<button type='button' class='btn btn-sm btn-outline' data-dept-view='" + ctx.esc(r.code) + "'>View Details</button>";
        });
      c.querySelectorAll("[data-dept-view]").forEach(function (b) {
        b.onclick = function () {
          var d = depts.find(function (x) { return x.code === b.dataset.deptView; }) || {};
          var dBuds = budgets.filter(function (x) { return String(x.department || "").indexOf(d.code || "") >= 0; });
          ctx.openModal("Department Details — " + (d.name || d.code),
            "<div class='kv-grid' style='margin-bottom:14px;'>" +
            "<div><div class='kv-key'>Code</div><div class='kv-val'>" + ctx.esc(d.code) + "</div></div>" +
            "<div><div class='kv-key'>Department</div><div class='kv-val'>" + ctx.esc(d.name) + "</div></div>" +
            "<div><div class='kv-key'>HOD</div><div class='kv-val'>" + ctx.esc(d.hod) + "</div></div>" +
            "<div><div class='kv-key'>Budget Requests</div><div class='kv-val'>" + dBuds.length + "</div></div></div>" +
            (dBuds.length ? tableHtml("Department Budgets", dBuds, [{ key: "title", label: "Title" }, { key: "amount", label: "Amount", money: true }, { key: "status", label: "Status", badge: true }], ctx) : "<p class='text-muted'>No budget requests recorded.</p>"));
        };
      });
      return;
    }

    // ---- 7. APPROVALS ----
    if (mod === "Approvals") {
      var pendBud = budgets.filter(function (x) { return String(x.status).toLowerCase() === "pending"; }).length;
      var pendCert = certs.filter(function (x) { return String(x.status).toLowerCase() === "pending"; }).length;
      var pendLv = leaves.filter(function (x) { return String(x.status).toLowerCase() === "pending"; }).length;
      var pendCon = concessions.filter(function (x) { return String(x.status).toLowerCase() === "pending"; }).length;
      var pendInc = incidents.filter(function (x) { return String(x.status).toLowerCase() === "open"; }).length;
      c.innerHTML = header(mod, "Unified Principal approval inbox for budgets, certificates, leaves, concessions, incidents, and results.",
        "<button type='button' class='btn btn-sm btn-outline' id='btnApvRet'>Return Results</button>" +
        "<button type='button' class='btn btn-sm btn-primary' id='btnApvRes'>Approve & Publish Results</button>", ctx) +
        "<section class='pr-queue-bar'>" +
        "<div class='pr-queue-pill'><strong>" + pendBud + "</strong><span>Budgets</span></div>" +
        "<div class='pr-queue-pill'><strong>" + pendCert + "</strong><span>Certificates</span></div>" +
        "<div class='pr-queue-pill'><strong>" + pendLv + "</strong><span>Leaves</span></div>" +
        "<div class='pr-queue-pill'><strong>" + pendCon + "</strong><span>Concessions</span></div>" +
        "<div class='pr-queue-pill'><strong>" + pendInc + "</strong><span>Incidents</span></div></section>" +
        tableHtml("Budget Requests", budgets, [
          { key: "id", label: "ID" }, { key: "department", label: "Dept" }, { key: "title", label: "Title" },
          { key: "amount", label: "Amount", money: true }, { key: "status", label: "Status", badge: true },
        ], ctx, null, function (r) {
          if (String(r.status).toLowerCase() !== "pending") return "<span class='text-muted'>Decided</span>";
          return "<button type='button' class='btn btn-sm btn-primary' data-bud-id='" + ctx.esc(r.id) + "' data-bud-dec='Approved'>Approve</button> " +
            "<button type='button' class='btn btn-sm btn-danger' data-bud-id='" + ctx.esc(r.id) + "' data-bud-dec='Rejected'>Reject</button>";
        }) +
        tableHtml("Certificate Requests", certs, [
          { key: "id", label: "ID" }, { key: "student_id", label: "Student" }, { key: "type", label: "Type" }, { key: "status", label: "Status", badge: true },
        ], ctx, null, function (r) {
          if (String(r.status).toLowerCase() !== "pending") return "<span class='text-muted'>Decided</span>";
          return "<button type='button' class='btn btn-sm btn-primary' data-cert-id='" + ctx.esc(r.id) + "' data-cert-stu='" + ctx.esc(r.student_id) + "' data-cert-dec='Approved'>Approve</button> " +
            "<button type='button' class='btn btn-sm btn-danger' data-cert-id='" + ctx.esc(r.id) + "' data-cert-stu='" + ctx.esc(r.student_id) + "' data-cert-dec='Rejected'>Reject</button>";
        }) +
        tableHtml("Faculty / Staff Leave Escalations", leaves, [
          { key: "id", label: "ID" }, { key: "applicant", label: "Applicant" }, { key: "days", label: "Days" }, { key: "reason", label: "Reason" }, { key: "status", label: "Status", badge: true },
        ], ctx, null, function (r) {
          return "<button type='button' class='btn btn-sm btn-primary' data-lv-id='" + ctx.esc(r.id) + "' data-lv-dec='Approved'>Approve</button> " +
            "<button type='button' class='btn btn-sm btn-danger' data-lv-id='" + ctx.esc(r.id) + "' data-lv-dec='Rejected'>Reject</button>";
        }) +
        tableHtml("Fee Concessions", concessions, [
          { key: "id", label: "ID" }, { key: "student_id", label: "Student" }, { key: "type", label: "Type" }, { key: "amount", label: "Amount", money: true }, { key: "status", label: "Status", badge: true },
        ], ctx, null, function (r) {
          return "<button type='button' class='btn btn-sm btn-primary' data-con-id='" + ctx.esc(r.id) + "' data-con-dec='Approved'>Approve</button> " +
            "<button type='button' class='btn btn-sm btn-danger' data-con-id='" + ctx.esc(r.id) + "' data-con-dec='Rejected'>Reject</button>";
        }) +
        tableHtml("Examination Incidents", incidents, [
          { key: "id", label: "ID" }, { key: "exam_id", label: "Exam" }, { key: "summary", label: "Summary" }, { key: "status", label: "Status", badge: true },
        ], ctx, null, function (r) {
          return "<button type='button' class='btn btn-sm btn-outline' data-inc-res='" + ctx.esc(r.id) + "'>Resolve</button>";
        });
      document.getElementById("btnApvRet").onclick = openReturnResultsModal;
      document.getElementById("btnApvRes").onclick = function () {
        if (confirm("Approve and publish results to Students & Parents?")) {
          apiCall("/api/principal/results/publish", "POST", {}, ctx, "Results published.");
        }
      };
      wireApprovals();
      return;
    }

    // ---- 8. NOTICES ----
    if (mod === "Notices") {
      c.innerHTML = header(mod, "Publish targeted institutional circulars and archive old notices.",
        "<button type='button' class='btn btn-sm btn-primary' id='btnNewCirc'>Issue Circular</button>", ctx) +
        tableHtml("Circulars & Notifications", circulars, [
          { key: "id", label: "ID" }, { key: "title", label: "Title" }, { key: "audience", label: "Audience" },
          { key: "message", label: "Message" }, { key: "status", label: "Status", badge: true },
        ], ctx, null, function (r) {
          if (String(r.status).toLowerCase() === "archived") return "<span class='text-muted'>Archived</span>";
          return "<button type='button' class='btn btn-sm btn-outline' data-arch='" + ctx.esc(r.id) + "'>Archive</button>";
        });
      document.getElementById("btnNewCirc").onclick = openCircularModal;
      c.querySelectorAll("[data-arch]").forEach(function (b) {
        b.onclick = function () { apiCall("/api/principal/circulars/" + b.dataset.arch + "/archive", "POST", {}, ctx, "Circular archived."); };
      });
      return;
    }

    // ---- 9. REPORTS ----
    c.innerHTML = header(mod, "Export live institutional reports to CSV.", "", ctx) +
      "<section class='grid-3'>" +
      "<div class='pr-report-tile'><div><div class='pr-report-tile-title'>Performance Matrix</div><div class='text-muted'>" + areas.length + " operational area(s)</div></div><button type='button' class='btn btn-sm btn-outline' id='pArea'>Export CSV</button></div>" +
      "<div class='pr-report-tile'><div><div class='pr-report-tile-title'>Departments</div><div class='text-muted'>" + depts.length + " department(s)</div></div><button type='button' class='btn btn-sm btn-outline' id='pDept'>Export CSV</button></div>" +
      "<div class='pr-report-tile'><div><div class='pr-report-tile-title'>Budget Requests</div><div class='text-muted'>" + budgets.length + " record(s)</div></div><button type='button' class='btn btn-sm btn-outline' id='pBud'>Export CSV</button></div>" +
      "<div class='pr-report-tile'><div><div class='pr-report-tile-title'>Certificates</div><div class='text-muted'>" + certs.length + " record(s)</div></div><button type='button' class='btn btn-sm btn-outline' id='pCert'>Export CSV</button></div>" +
      "<div class='pr-report-tile'><div><div class='pr-report-tile-title'>Expenses</div><div class='text-muted'>" + expenses.length + " record(s)</div></div><button type='button' class='btn btn-sm btn-outline' id='pExp'>Export CSV</button></div>" +
      "<div class='pr-report-tile'><div><div class='pr-report-tile-title'>Payroll</div><div class='text-muted'>" + payroll.length + " record(s)</div></div><button type='button' class='btn btn-sm btn-outline' id='pPay'>Export CSV</button></div>" +
      "<div class='pr-report-tile'><div><div class='pr-report-tile-title'>Audit Logs</div><div class='text-muted'>" + audit.length + " log entry(ies)</div></div><button type='button' class='btn btn-sm btn-outline' id='pAud'>Export CSV</button></div>" +
      "</section>" +
      tableHtml("Recent Audit Trail", audit, [{ key: "actor", label: "Actor" }, { key: "action", label: "Action" }, { key: "at", label: "Timestamp" }], ctx);
    document.getElementById("pArea").onclick = function () { downloadCsv("institution-performance.csv", areas); };
    document.getElementById("pDept").onclick = function () { downloadCsv("departments.csv", depts); };
    document.getElementById("pBud").onclick = function () { downloadCsv("budget-requests.csv", budgets); };
    document.getElementById("pCert").onclick = function () { downloadCsv("certificates.csv", certs); };
    document.getElementById("pExp").onclick = function () { downloadCsv("expenses.csv", expenses); };
    document.getElementById("pPay").onclick = function () { downloadCsv("payroll.csv", payroll); };
    document.getElementById("pAud").onclick = function () { downloadCsv("audit-logs.csv", audit); };
  };
})();
