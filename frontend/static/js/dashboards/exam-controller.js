/* Examination Controller Dashboard — Vanilla JS module renderer (zero React/Next.js)
 * Reuses CMS design tokens & classes from main.css and calls live Django-Bolt APIs.
 */
(function () {
  var _cache = {};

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

  function downloadCsv(filename, rows, esc) {
    if (!rows || !rows.length) return;
    var keys = Object.keys(rows[0]).filter(function (k) { return typeof rows[0][k] !== "object" || rows[0][k] === null; });
    var csv = [keys.join(",")].concat(rows.map(function (r) {
      return keys.map(function (k) {
        return '"' + String(r[k] == null ? "" : r[k]).replace(/"/g, '""') + '"';
      }).join(",");
    })).join("\n");
    var blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    var a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  function tableHtml(title, rows, cols, ctx, extraAction, rowActionFn) {
    if (!rows || !rows.length) {
      return "<section class='card'><div class='row' style='margin-bottom:6px;'><h2 class='section-title'>" +
        ctx.esc(title) + "</h2>" + (extraAction || "") + "</div><p class='text-muted' style='margin:0;'>No records available.</p></section>";
    }
    var head = cols.map(function (c) { return "<th>" + ctx.esc(c.label) + "</th>"; }).join("") + (rowActionFn ? "<th>Actions</th>" : "");
    var body = rows.map(function (r, idx) {
      return "<tr data-searchable='1'>" + cols.map(function (c) {
        var val = typeof c.render === "function" ? c.render(r) : r[c.key];
        if (c.badge) return "<td><span class='pill " + ctx.statusClass(val) + "'>" + ctx.esc(val) + "</span></td>";
        if (c.raw) return "<td>" + val + "</td>";
        return "<td>" + ctx.esc(val) + "</td>";
      }).join("") + (rowActionFn ? "<td style='white-space:nowrap;'>" + rowActionFn(r, idx) + "</td>" : "") + "</tr>";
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

  function kpi(label, val, sub, onClickAttr, ctx) {
    var tag = onClickAttr ? "button type='button' " + onClickAttr : "div";
    var end = onClickAttr ? "button" : "div";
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
      if (res && res.ok === false) throw new Error(res.error || "Operation failed");
      ctx.closeModal();
      ctx.showToast(okMsg || "Updated successfully.");
      await ctx.refresh();
    } catch (e) {
      ctx.showToast(e.message || "Request failed");
    }
  }

  function openFormModal(title, fieldsHtml, onSubmit, submitLabel, ctx) {
    ctx.openModal(title,
      "<form id='exmModalForm' class='stack' style='gap:12px;'>" + fieldsHtml +
      "<div class='row' style='justify-content:flex-end;gap:8px;margin-top:4px;'>" +
      "<button type='button' class='btn' id='exmModalCancel'>Cancel</button>" +
      "<button type='submit' class='btn btn-primary' id='exmModalSubmit'>" + ctx.esc(submitLabel || "Save") + "</button></div></form>");
    document.getElementById("exmModalCancel").onclick = ctx.closeModal;
    document.getElementById("exmModalForm").onsubmit = async function (e) {
      e.preventDefault();
      var btn = document.getElementById("exmModalSubmit");
      btn.disabled = true;
      btn.textContent = "Saving...";
      try { await onSubmit(new FormData(e.target)); }
      finally { btn.disabled = false; btn.textContent = submitLabel || "Save"; }
    };
  }

  function pendingNotice(title, reason, ctx) {
    return "<div class='alert alert-info'><strong>" + ctx.esc(title) + ":</strong> " + ctx.esc(reason) + "</div>";
  }

  window.cmsModuleRenderer = function (mod, payload, ctx) {
    // Cache dashboard snapshot fields for dropdowns on dedicated endpoints
    if (payload && payload.exam_cycles) _cache.exam_cycles = payload.exam_cycles;
    if (payload && payload.exams) _cache.exams = payload.exams;
    if (payload && payload.exam_rooms) _cache.exam_rooms = payload.exam_rooms;
    if (payload && payload.subjects) _cache.subjects = payload.subjects;
    if (payload && payload.faculty_options) _cache.faculty_options = payload.faculty_options;
    if (payload && payload.student_options) _cache.student_options = payload.student_options;

    var exams = payload.exams || _cache.exams || [];
    var cycles = payload.exam_cycles || _cache.exam_cycles || [];
    var eligibility = payload.eligibility || [];
    var regs = payload.exam_registrations || [];
    var hallTickets = payload.hall_tickets || [];
    var timetable = payload.exam_timetable || [];
    var rooms = payload.exam_rooms || _cache.exam_rooms || [];
    var seating = payload.exam_seating || [];
    var duties = payload.invigilation_duties || [];
    var incidents = payload.exam_incidents || [];
    var marks = payload.internal_marks || [];
    var results = payload.results || [];
    var revals = payload.revaluation_requests || [];
    var notices = payload.exam_notifications || [];
    var fees = payload.fees || [];
    var history = payload.exam_history || [];
    var auditLogs = payload.audit_logs || [];
    var kpis = payload.kpis || {};
    var c = ctx.container;

    function openCreateExam() {
      openFormModal("Create Examination Session",
        "<div class='field'><label>Examination Name</label><input name='name' placeholder='e.g. B.Tech Sem 5 Mid-II' required /></div>" +
        "<div class='field'><label>Subject Code</label><input name='subject_code' placeholder='e.g. CS501' required /></div>" +
        "<div class='field'><label>Examination Date</label><input name='date' type='date' required /></div>",
        function (fd) {
          return apiCall("/api/exam-controller/exams", "POST", {
            name: fd.get("name"), subject_code: fd.get("subject_code"), date: fd.get("date"),
          }, ctx, "Examination scheduled and connected dashboards notified.");
        }, "Schedule Examination", ctx);
    }

    function openRegWindow(defaultCycle) {
      var opts = (cycles.length ? cycles : [{ id: "CYC-2026-R", name: "Regular" }, { id: "CYC-2026-S", name: "Supplementary" }])
        .map(function (cy) { return "<option value='" + ctx.esc(cy.id) + "'" + (cy.id === defaultCycle ? " selected" : "") + ">" + ctx.esc(cy.id + " — " + (cy.name || "")) + "</option>"; }).join("");
      openFormModal("Update Registration Window",
        "<div class='field'><label>Examination Cycle</label><select name='cycle_id'>" + opts + "</select></div>" +
        "<div class='field'><label>Registration Status</label><select name='status'><option>Open</option><option>Closed</option></select></div>" +
        "<div class='form-grid'><div class='field'><label>Opens On</label><input name='reg_open' type='date' /></div>" +
        "<div class='field'><label>Closes On</label><input name='reg_close' type='date' /></div></div>",
        function (fd) {
          var body = { cycle_id: fd.get("cycle_id"), status: fd.get("status") };
          if (fd.get("reg_open")) body.reg_open = fd.get("reg_open");
          if (fd.get("reg_close")) body.reg_close = fd.get("reg_close");
          return apiCall("/api/exam-controller/registration-window", "PATCH", body, ctx, "Registration window updated.");
        }, "Save Window", ctx);
    }

    function openComposeNotice() {
      openFormModal("Compose Examination Notification",
        "<div class='field'><label>Title</label><input name='title' required placeholder='e.g. Hall Ticket Release Notice' /></div>" +
        "<div class='field'><label>Message</label><textarea name='message' required placeholder='Write examination instructions...'></textarea></div>" +
        "<div class='form-grid'><div class='field'><label>Category</label><select name='exam_type'><option>Regular</option><option>Supplementary</option><option>Practical</option><option>General</option></select></div>" +
        "<div class='field'><label>Priority</label><select name='priority'><option>Normal</option><option>High</option><option>Urgent</option></select></div></div>" +
        "<div class='field'><label>Target Audience</label><select name='target_roles'><option value='student,faculty,hod,parent'>Students, Faculty, HOD & Parents</option><option value='student,parent'>Students & Parents</option><option value='faculty,hod'>Faculty & HOD</option><option value='principal,hod'>Principal & HOD</option></select></div>",
        function (fd) {
          return apiCall("/api/exam-controller/notifications", "POST", {
            title: fd.get("title"), message: fd.get("message"), exam_type: fd.get("exam_type"),
            priority: fd.get("priority"), target_roles: fd.get("target_roles"),
          }, ctx, "Notification published to selected dashboards.");
        }, "Publish Notification", ctx);
    }

    function openAddTimetable() {
      openFormModal("Add Timetable Entry",
        "<div class='field'><label>Examination Name</label><input name='exam_name' value='Semester End Exam' required /></div>" +
        "<div class='form-grid'><div class='field'><label>Subject Code</label><input name='subject_code' placeholder='e.g. CS501' required /></div>" +
        "<div class='field'><label>Exam Type</label><select name='exam_type'><option>Theory</option><option>Practical</option><option>Viva</option></select></div></div>" +
        "<div class='form-grid'><div class='field'><label>Date</label><input name='date' type='date' required /></div>" +
        "<div class='field'><label>Semester</label><input name='semester' type='number' min='1' max='8' value='5' required /></div></div>" +
        "<div class='form-grid'><div class='field'><label>Start Time</label><input name='start_time' value='09:30' required /></div>" +
        "<div class='field'><label>End Time</label><input name='end_time' value='12:30' required /></div></div>" +
        "<div class='field'><label>Room No</label><input name='room_no' placeholder='ROOM-101' required /></div>",
        function (fd) {
          return apiCall("/api/exam-controller/timetable", "POST", {
            exam_name: fd.get("exam_name"), subject_code: fd.get("subject_code"), date: fd.get("date"),
            start_time: fd.get("start_time"), end_time: fd.get("end_time"), room_no: fd.get("room_no"),
            exam_type: fd.get("exam_type"), semester: Number(fd.get("semester") || 5),
          }, ctx, "Timetable entry published.");
        }, "Publish Entry", ctx);
    }

    function openAddRoom() {
      openFormModal("Add Examination Room",
        "<div class='form-grid'><div class='field'><label>Room ID</label><input name='id' placeholder='ROOM-204' required /></div>" +
        "<div class='field'><label>Block</label><input name='block' placeholder='Block B' required /></div></div>" +
        "<div class='form-grid'><div class='field'><label>Floor</label><input name='floor' type='number' min='0' value='2' required /></div>" +
        "<div class='field'><label>Benches</label><input name='benches' type='number' min='1' value='15' required /></div>" +
        "<div class='field'><label>Seats / Bench</label><input name='per_bench' type='number' min='1' max='4' value='2' required /></div></div>",
        function (fd) {
          return apiCall("/api/exam-controller/rooms", "POST", {
            id: fd.get("id"), block: fd.get("block"), floor: Number(fd.get("floor") || 1),
            benches: Number(fd.get("benches") || 15), per_bench: Number(fd.get("per_bench") || 2),
          }, ctx, "Examination room added.");
        }, "Add Room", ctx);
    }

    function openAllocateSeat() {
      var rOpts = rooms.map(function (r) { return "<option value='" + ctx.esc(r.id) + "'>" + ctx.esc(r.id + " (" + r.allocated + "/" + r.capacity + ")") + "</option>"; }).join("");
      openFormModal("Allocate Examination Seat",
        "<div class='form-grid'><div class='field'><label>Examination</label><input name='exam_name' placeholder='Semester End Exam' required /></div>" +
        "<div class='field'><label>Exam Date</label><input name='date' type='date' required /></div></div>" +
        "<div class='form-grid'><div class='field'><label>Subject Code</label><input name='subject_code' placeholder='CS501' required /></div>" +
        "<div class='field'><label>Student ID</label><input name='student_id' placeholder='USR-STU-1' required /></div></div>" +
        "<div class='form-grid'><div class='field'><label>Room</label><select name='room_no' required>" + (rOpts || "<option value='ROOM-101'>ROOM-101</option>") + "</select></div>" +
        "<div class='field'><label>Seat No</label><input name='seat_no' placeholder='A-12' required /></div></div>",
        function (fd) {
          return apiCall("/api/exam-controller/seating", "POST", {
            exam_name: fd.get("exam_name"), date: fd.get("date"), subject_code: fd.get("subject_code"),
            student_id: fd.get("student_id"), room_no: fd.get("room_no"), seat_no: fd.get("seat_no"),
          }, ctx, "Seat allocated and capacity updated.");
        }, "Allocate Seat", ctx);
    }

    function openAssignDuty() {
      var eOpts = exams.map(function (e) { return "<option value='" + ctx.esc(e.id) + "'>" + ctx.esc(e.id + " — " + e.name) + "</option>"; }).join("");
      var rOpts = rooms.map(function (r) { return "<option value='" + ctx.esc(r.id) + "'>" + ctx.esc(r.id) + "</option>"; }).join("");
      openFormModal("Assign Invigilation Duty",
        "<div class='field'><label>Examination</label><select name='exam_id' required>" + (eOpts || "<option value='EXM-1'>EXM-1</option>") + "</select></div>" +
        "<div class='form-grid'><div class='field'><label>Room</label><select name='room_id' required>" + (rOpts || "<option value='ROOM-101'>ROOM-101</option>") + "</select></div>" +
        "<div class='field'><label>Faculty ID</label><input name='faculty_id' value='USR-FAC-1' required /></div></div>" +
        "<div class='field'><label>Session</label><select name='session'><option>FN (09:30-12:30)</option><option>AN (14:00-17:00)</option></select></div>",
        function (fd) {
          return apiCall("/api/exam-controller/duties", "POST", {
            exam_id: fd.get("exam_id"), room_id: fd.get("room_id"),
            faculty_id: fd.get("faculty_id"), session: fd.get("session"),
          }, ctx, "Invigilation duty assigned and faculty notified.");
        }, "Assign Duty", ctx);
    }

    function openLogIncident() {
      var eOpts = exams.map(function (e) { return "<option value='" + ctx.esc(e.id) + "'>" + ctx.esc(e.id + " — " + e.name) + "</option>"; }).join("");
      openFormModal("Record Malpractice / Incident",
        "<div class='form-grid'><div class='field'><label>Examination</label><select name='exam_id' required>" + (eOpts || "<option value='EXM-1'>EXM-1</option>") + "</select></div>" +
        "<div class='field'><label>Room ID</label><input name='room_id' placeholder='ROOM-101' required /></div></div>" +
        "<div class='field'><label>Incident Summary</label><textarea name='summary' required placeholder='Describe the incident...'></textarea></div>",
        function (fd) {
          return apiCall("/api/exam-controller/incidents", "POST", {
            exam_id: fd.get("exam_id"), room_id: fd.get("room_id"), summary: fd.get("summary"),
          }, ctx, "Incident recorded and Principal/HOD notified.");
        }, "Log Incident", ctx);
    }

    // ---- 1. EXAMINATION OVERVIEW ----
    if (mod === "Examination Overview") {
      var reg = Number(kpis.registered_students || eligibility.length || 0);
      var elig = Number(kpis.eligible_students || 0);
      var eligPct = reg ? (elig / reg) * 100 : 100;
      var cap = Number(kpis.room_capacity || 0);
      var alloc = Number(kpis.seats_allocated || 0);
      var seatPct = cap ? (alloc / cap) * 100 : 0;
      var marksPct = Number(kpis.marks_submission_pct || 0);
      var issued = Number(kpis.hall_tickets_issued || 0);
      var pendingTasks = Number(kpis.pending_tasks || 0);
      var pubCount = results.filter(function (r) { return String(r.status).toLowerCase() === "published"; }).length;
      var resPct = results.length ? (pubCount / results.length) * 100 : 0;

      c.innerHTML =
        "<section class='cms-welcome-card'><div class='row'>" +
        "<div><h1 class='page-title'>Welcome back, Examination Controller</h1>" +
        "<p class='text-muted' style='margin:4px 0 0;'>Examination Cell · Academic Year " + ctx.esc((payload.institution && payload.institution.academic_year) || "2026-27") +
        " · Active Cycle: " + ctx.esc((cycles[0] && cycles[0].name) || "Regular Examinations") + "</p></div>" +
        "<span class='pill ok'>" + ctx.esc((cycles[0] && cycles[0].status) || "Active") + "</span></div>" +
        "<div class='row' style='margin-top:14px;gap:8px;justify-content:flex-start;'>" +
        "<button type='button' class='btn btn-sm btn-primary' id='qaCreateExam'>Create Examination</button>" +
        "<button type='button' class='btn btn-sm btn-outline' id='qaOpenReg'>Registration Window</button>" +
        "<button type='button' class='btn btn-sm btn-outline' id='qaReleaseHT'>Release Hall Tickets</button>" +
        "<button type='button' class='btn btn-sm btn-outline' id='qaAddTT'>Add Timetable</button>" +
        "<button type='button' class='btn btn-sm btn-outline' id='qaSeat'>Allocate Seating</button>" +
        "<button type='button' class='btn btn-sm btn-outline' id='qaDuty'>Assign Invigilator</button>" +
        "<button type='button' class='btn btn-sm btn-secondary' id='qaPublishRes'>Submit Results to Principal</button></div></section>" +
        "<section class='kpi-grid'>" +
        kpi("Active Examinations", exams.length, "Current cycle", "data-nav='Examination Calendar'", ctx) +
        kpi("Registered Students", reg, "Eligible: " + elig, "data-nav='Exam Registration Management'", ctx) +
        kpi("Eligible Students", elig, "Ineligible: " + Math.max(0, reg - elig), "data-nav='Student Eligibility'", ctx) +
        kpi("Hall Tickets Released", issued, "Of " + exams.length + " exam(s)", "data-nav='Hall Ticket Management'", ctx) +
        kpi("Marks Submission", marksPct + "%", marks.length + " record(s)", "data-nav='Internal Marks Collection'", ctx) +
        kpi("Seats Allocated", alloc + "/" + cap, rooms.length + " room(s)", "data-nav='Seating Arrangement'", ctx) +
        kpi("Results Published", pubCount + "/" + results.length, "Principal approval enforced", "data-nav='Result Publication'", ctx) +
        kpi("Pending Tasks", pendingTasks, "Require attention", "data-nav='Examination Malpractice / Incident Records'", ctx) +
        "</section>" +
        "<section class='grid-3'>" +
        donut(eligPct, "var(--color-success)", "Eligibility Verified", elig + "/" + reg + " students eligible") +
        donut(seatPct, "var(--color-primary)", "Seating Utilization", alloc + "/" + cap + " seats allocated") +
        donut(resPct, "var(--color-accent)", "Results Published", pubCount + "/" + results.length + " result set(s)") +
        "</section>" +
        "<section class='grid-3'>" +
        tableHtml("Before: Upcoming Exams", exams.slice(0, 5), [{ key: "name", label: "Exam" }, { key: "date", label: "Date" }, { key: "hall_ticket", label: "Hall Ticket", badge: true }], ctx) +
        tableHtml("During: Rooms & Duties", rooms.slice(0, 5), [{ key: "id", label: "Room" }, { key: "block", label: "Block" }, { key: "capacity", label: "Cap" }, { key: "allocated", label: "Used" }], ctx) +
        tableHtml("After: Results & Reval", results.slice(0, 5), [{ key: "semester", label: "Sem" }, { key: "sgpa", label: "SGPA" }, { key: "status", label: "Status", badge: true }], ctx) +
        "</section>";

      document.getElementById("qaCreateExam").onclick = openCreateExam;
      document.getElementById("qaOpenReg").onclick = function () { openRegWindow("CYC-2026-R"); };
      document.getElementById("qaReleaseHT").onclick = function () {
        if (confirm("Release hall tickets for all eligible students?")) apiCall("/api/exam-controller/hall-tickets/release", "POST", {}, ctx, "Hall tickets released.");
      };
      document.getElementById("qaAddTT").onclick = openAddTimetable;
      document.getElementById("qaSeat").onclick = openAllocateSeat;
      document.getElementById("qaDuty").onclick = openAssignDuty;
      document.getElementById("qaPublishRes").onclick = function () {
        if (confirm("Submit processed results for Principal approval?")) apiCall("/api/exam-controller/results/publish", "POST", {}, ctx, "Results submitted to Principal.");
      };
      c.querySelectorAll("[data-nav]").forEach(function (el) { el.onclick = function () { ctx.navigate(el.dataset.nav); }; });
      return;
    }

    // ---- 2. CALENDAR & 4. SESSIONS ----
    if (mod === "Examination Calendar" || mod === "Examination Sessions") {
      c.innerHTML = header(mod, "Manage examination cycles, registration windows, and scheduled sessions.",
        "<button type='button' class='btn btn-sm btn-outline' id='btnWin'>Update Reg Window</button>" +
        "<button type='button' class='btn btn-sm btn-primary' id='btnNewExam'>Create Examination</button>", ctx) +
        tableHtml("Examination Cycles", cycles, [
          { key: "id", label: "Cycle ID" }, { key: "name", label: "Name" }, { key: "type", label: "Type" },
          { key: "reg_open", label: "Reg Opens" }, { key: "reg_close", label: "Reg Closes" }, { key: "status", label: "Status", badge: true },
        ], ctx) +
        tableHtml("Scheduled Examinations", exams, [
          { key: "id", label: "Exam ID" }, { key: "name", label: "Name" }, { key: "subject_code", label: "Subject" },
          { key: "date", label: "Date" }, { key: "hall_ticket", label: "Hall Ticket", badge: true }, { key: "status", label: "Status", badge: true },
        ], ctx);
      document.getElementById("btnWin").onclick = function () { openRegWindow("CYC-2026-R"); };
      document.getElementById("btnNewExam").onclick = openCreateExam;
      return;
    }

    // ---- 3. NOTIFICATIONS ----
    if (mod === "Examination Notifications") {
      c.innerHTML = header(mod, "Compose and publish examination announcements to Student, Faculty, HOD, and Parent portals.",
        "<button type='button' class='btn btn-sm btn-primary' id='btnNewNotice'>Compose & Publish</button>", ctx) +
        tableHtml("Examination Notices", notices, [
          { key: "title", label: "Title" }, { key: "message", label: "Message" },
          { key: "exam_type", label: "Category" }, { key: "status", label: "Status", badge: true },
        ], ctx);
      document.getElementById("btnNewNotice").onclick = openComposeNotice;
      return;
    }

    // ---- 5. REGISTRATIONS ----
    if (mod === "Exam Registration Management") {
      c.innerHTML = header(mod, "Review and decide student examination registrations (requires Accountant payment verification before confirmation).",
        "<button type='button' class='btn btn-sm btn-outline' id='btnExpReg'>Export CSV</button>", ctx) +
        tableHtml("Student Registrations", regs, [
          { key: "id", label: "ID" }, { key: "student_id", label: "Student" }, { key: "subject_code", label: "Subject" },
          { key: "payment_status", label: "Payment", badge: true }, { key: "status", label: "Status", badge: true },
        ], ctx, null, function (r) {
          return "<button type='button' class='btn btn-sm btn-primary' data-reg-ok='" + ctx.esc(r.id) + "'>Confirm</button> " +
            "<button type='button' class='btn btn-sm btn-danger' data-reg-no='" + ctx.esc(r.id) + "'>Reject</button>";
        });
      document.getElementById("btnExpReg").onclick = function () { downloadCsv("exam-registrations.csv", regs, ctx.esc); };
      c.querySelectorAll("[data-reg-ok]").forEach(function (b) {
        b.onclick = function () { apiCall("/api/exam-controller/registrations/" + b.dataset.regOk + "/decide", "POST", { decision: "Confirmed", remarks: "Verified & confirmed" }, ctx, "Registration confirmed."); };
      });
      c.querySelectorAll("[data-reg-no]").forEach(function (b) {
        b.onclick = function () { apiCall("/api/exam-controller/registrations/" + b.dataset.regNo + "/decide", "POST", { decision: "Rejected", remarks: "Rejected by Examination Controller" }, ctx, "Registration rejected."); };
      });
      return;
    }

    // ---- 6. ELIGIBILITY ----
    if (mod === "Student Eligibility") {
      var eligCount = eligibility.filter(function (e) { return e.eligible; }).length;
      c.innerHTML = header(mod, "Authoritative rule: ≥75% attendance AND zero outstanding examination fee dues.",
        "<button type='button' class='btn btn-sm btn-outline' id='btnExpElig'>Export CSV</button>", ctx) +
        "<section class='kpi-grid'>" +
        kpi("Total Students", eligibility.length, "", null, ctx) +
        kpi("Eligible", eligCount, "Cleared for hall tickets", null, ctx) +
        kpi("Not Eligible", eligibility.length - eligCount, "Attendance / fee hold", null, ctx) +
        "</section>" +
        tableHtml("Eligibility Verification", eligibility, [
          { key: "student_id", label: "Student ID" }, { key: "name", label: "Name" },
          { key: "attendance_pct", label: "Attendance %" }, { key: "exam_fee_due", label: "Exam Fee Due (₹)" },
          { key: "status", label: "Status", badge: true },
        ], ctx);
      document.getElementById("btnExpElig").onclick = function () { downloadCsv("student-eligibility.csv", eligibility, ctx.esc); };
      return;
    }

    // ---- 7. HALL TICKETS ----
    if (mod === "Hall Ticket Management") {
      c.innerHTML = header(mod, "Release hall tickets. Ineligible students are automatically blocked by the backend.",
        "<button type='button' class='btn btn-sm btn-primary' id='btnRelHT'>Release Hall Tickets</button>", ctx) +
        tableHtml("Hall Tickets", hallTickets, [
          { key: "id", label: "ID" }, { key: "student_id", label: "Student" }, { key: "exam_name", label: "Exam" },
          { key: "status", label: "Status", badge: true }, { key: "block_reason", label: "Block Reason" },
        ], ctx, null, function (r) {
          return "<button type='button' class='btn btn-sm btn-outline' data-ht-view='" + ctx.esc(r.id) + "'>Preview</button>";
        });
      document.getElementById("btnRelHT").onclick = function () {
        apiCall("/api/exam-controller/hall-tickets/release", "POST", {}, ctx, "Hall tickets released (eligibility enforced).");
      };
      c.querySelectorAll("[data-ht-view]").forEach(function (b) {
        b.onclick = function () {
          var ht = hallTickets.find(function (x) { return x.id === b.dataset.htView; }) || {};
          ctx.openModal("Hall Ticket Preview — " + (ht.id || ""),
            "<div class='kv-grid'>" + Object.keys(ht).filter(function (k) { return typeof ht[k] !== "object"; }).map(function (k) {
              return "<div><div class='kv-key'>" + ctx.esc(ctx.pretty(k)) + "</div><div class='kv-val'>" + ctx.esc(ht[k]) + "</div></div>";
            }).join("") + "</div><div class='row' style='justify-content:flex-end;margin-top:14px;'><button type='button' class='btn btn-primary btn-sm' onclick='window.print()'>Print</button></div>");
        };
      });
      return;
    }

    // ---- 8. TIMETABLE ----
    if (mod === "Examination Timetable") {
      c.innerHTML = header(mod, "Publish subject-wise theory & practical examination schedules with conflict checks.",
        "<button type='button' class='btn btn-sm btn-primary' id='btnAddTT'>Add Timetable Entry</button>", ctx) +
        tableHtml("Examination Timetable", timetable, [
          { key: "subject_code", label: "Code" }, { key: "subject_name", label: "Subject" },
          { key: "date", label: "Date" }, { key: "start_time", label: "Start" }, { key: "end_time", label: "End" },
          { key: "room_no", label: "Room" }, { key: "status", label: "Status", badge: true },
        ], ctx);
      document.getElementById("btnAddTT").onclick = openAddTimetable;
      return;
    }

    // ---- 9. SEATING & 18. CENTRES/ROOMS ----
    if (mod === "Seating Arrangement" || mod === "Examination Centres and Rooms") {
      c.innerHTML = header(mod, "Manage rooms, bench capacity, and seat allocations (backend enforces capacity & duplicate checks).",
        "<button type='button' class='btn btn-sm btn-outline' id='btnAddRm'>Add Room</button>" +
        "<button type='button' class='btn btn-sm btn-primary' id='btnAllocSt'>Allocate Seat</button>", ctx) +
        tableHtml("Examination Rooms", rooms, [
          { key: "id", label: "Room" }, { key: "block", label: "Block" }, { key: "floor", label: "Floor" },
          { key: "benches", label: "Benches" }, { key: "per_bench", label: "Seats/Bench" },
          { key: "capacity", label: "Capacity" }, { key: "allocated", label: "Allocated" },
        ], ctx) +
        tableHtml("Seat Allocations", seating, [
          { key: "student_id", label: "Student" }, { key: "subject_code", label: "Subject" },
          { key: "date", label: "Date" }, { key: "room_no", label: "Room" }, { key: "seat_no", label: "Seat" },
        ], ctx);
      document.getElementById("btnAddRm").onclick = openAddRoom;
      document.getElementById("btnAllocSt").onclick = openAllocateSeat;
      return;
    }

    // ---- 10. INVIGILATORS ----
    if (mod === "Invigilator Management") {
      c.innerHTML = header(mod, "Assign faculty invigilation duties and notify assigned staff.",
        "<button type='button' class='btn btn-sm btn-primary' id='btnAsgDuty'>Assign Duty</button>", ctx) +
        tableHtml("Invigilation Duties", duties, [
          { key: "id", label: "Duty ID" }, { key: "exam_id", label: "Exam" }, { key: "room_id", label: "Room" },
          { key: "faculty_id", label: "Faculty" }, { key: "session", label: "Session" }, { key: "status", label: "Status", badge: true },
        ], ctx);
      document.getElementById("btnAsgDuty").onclick = openAssignDuty;
      return;
    }

    // ---- 11. INTERNAL MARKS / 22. MARKS VERIFICATION ----
    if (mod === "Internal Marks Collection" || mod === "Marks Verification") {
      c.innerHTML = header(mod, "Verify and lock Faculty-submitted internal assessment marks or request corrections.", "", ctx) +
        tableHtml("Internal Marks", marks, [
          { key: "student_id", label: "Student" }, { key: "subject_code", label: "Subject" },
          { key: "mid1", label: "Mid-1" }, { key: "mid2", label: "Mid-2" }, { key: "assignment", label: "Assignment" },
          { key: "status", label: "Status", badge: true },
        ], ctx, null, function (r) {
          return "<button type='button' class='btn btn-sm btn-primary' data-mv-ok='" + ctx.esc(r.subject_code) + "' data-mv-st='" + ctx.esc(r.student_id || "") + "'>Verify & Lock</button> " +
            "<button type='button' class='btn btn-sm btn-outline' data-mv-fix='" + ctx.esc(r.subject_code) + "' data-mv-st='" + ctx.esc(r.student_id || "") + "'>Request Fix</button>";
        });
      c.querySelectorAll("[data-mv-ok]").forEach(function (b) {
        b.onclick = function () { apiCall("/api/exam-controller/marks/verify", "POST", { subject_code: b.dataset.mvOk, student_id: b.dataset.mvSt || null, status: "Verified & Locked" }, ctx, "Internal marks verified & locked."); };
      });
      c.querySelectorAll("[data-mv-fix]").forEach(function (b) {
        b.onclick = function () { apiCall("/api/exam-controller/marks/verify", "POST", { subject_code: b.dataset.mvFix, student_id: b.dataset.mvSt || null, status: "Correction Requested" }, ctx, "Correction requested from Faculty."); };
      });
      return;
    }

    // ---- 12. RESULTS PROCESSING & 13. RESULT PUBLICATION ----
    if (mod === "Results Processing" || mod === "Result Publication") {
      c.innerHTML = header(mod, "Backend enforces Principal approval before results become Published to students & parents.",
        "<button type='button' class='btn btn-sm btn-primary' id='btnSubRes'>Submit for Principal Approval</button>", ctx) +
        tableHtml("Semester Results", results, [
          { key: "student_id", label: "Student" }, { key: "semester", label: "Sem" },
          { key: "sgpa", label: "SGPA" }, { key: "cgpa", label: "CGPA" },
          { key: "backlogs", label: "Backlogs" }, { key: "status", label: "Status", badge: true },
        ], ctx) +
        tableHtml("Internal Marks Input", marks, [
          { key: "student_id", label: "Student" }, { key: "subject_code", label: "Subject" }, { key: "status", label: "Status", badge: true },
        ], ctx);
      document.getElementById("btnSubRes").onclick = function () {
        apiCall("/api/exam-controller/results/publish", "POST", {}, ctx, "Results submitted for Principal approval.");
      };
      return;
    }

    // ---- 14. REVALUATION ----
    if (mod === "Revaluation") {
      c.innerHTML = header(mod, "Review revaluation requests and publish revised marks while preserving original records.", "", ctx) +
        tableHtml("Revaluation Requests", revals, [
          { key: "id", label: "ID" }, { key: "student_id", label: "Student" }, { key: "subject_code", label: "Subject" },
          { key: "revised_marks", label: "Revised Marks" }, { key: "status", label: "Status", badge: true },
        ], ctx, null, function (r) {
          return "<button type='button' class='btn btn-sm btn-primary' data-rev-id='" + ctx.esc(r.id) + "'>Decide</button>";
        });
      c.querySelectorAll("[data-rev-id]").forEach(function (b) {
        b.onclick = function () {
          var id = b.dataset.revId;
          openFormModal("Decide Revaluation — " + id,
            "<div class='field'><label>Decision</label><select name='decision'><option>Approved</option><option>Rejected</option><option>Revised Result Published</option></select></div>" +
            "<div class='field'><label>Revised Marks (optional)</label><input name='revised_marks' type='number' min='0' max='100' /></div>" +
            "<div class='field'><label>Remarks</label><textarea name='remarks' placeholder='Evaluation remarks...'></textarea></div>",
            function (fd) {
              var body = { decision: fd.get("decision"), remarks: fd.get("remarks") || "" };
              if (fd.get("revised_marks")) body.revised_marks = Number(fd.get("revised_marks"));
              return apiCall("/api/exam-controller/revaluations/" + id + "/decide", "POST", body, ctx, "Revaluation decision recorded.");
            }, "Save Decision", ctx);
        };
      });
      return;
    }

    // ---- 15. SUPPLEMENTARY ----
    if (mod === "Supplementary Examinations") {
      var supp = cycles.filter(function (cy) { return String(cy.type || cy.name || "").toLowerCase().indexOf("supp") >= 0; });
      c.innerHTML = header(mod, "Manage supplementary examination windows and backlog student cycles.",
        "<button type='button' class='btn btn-sm btn-primary' id='btnSuppWin'>Update Supplementary Window</button>", ctx) +
        tableHtml("Supplementary Cycles", supp.length ? supp : cycles, [
          { key: "id", label: "ID" }, { key: "name", label: "Name" }, { key: "reg_open", label: "Opens" },
          { key: "reg_close", label: "Closes" }, { key: "status", label: "Status", badge: true },
        ], ctx);
      document.getElementById("btnSuppWin").onclick = function () { openRegWindow("CYC-2026-S"); };
      return;
    }

    // ---- 16. REPORTS ----
    if (mod === "Examination Reports") {
      c.innerHTML = header(mod, "Export live examination datasets to CSV.", "", ctx) +
        "<section class='grid-3'>" +
        "<div class='card stack'><strong>Examinations Report</strong><span class='text-muted'>" + exams.length + " record(s)</span><button type='button' class='btn btn-sm btn-outline' id='expEx'>Export CSV</button></div>" +
        "<div class='card stack'><strong>Eligibility Report</strong><span class='text-muted'>" + eligibility.length + " record(s)</span><button type='button' class='btn btn-sm btn-outline' id='expEl'>Export CSV</button></div>" +
        "<div class='card stack'><strong>Results Report</strong><span class='text-muted'>" + results.length + " record(s)</span><button type='button' class='btn btn-sm btn-outline' id='expRe'>Export CSV</button></div>" +
        "<div class='card stack'><strong>Seating Report</strong><span class='text-muted'>" + seating.length + " record(s)</span><button type='button' class='btn btn-sm btn-outline' id='expSe'>Export CSV</button></div>" +
        "<div class='card stack'><strong>Invigilation Report</strong><span class='text-muted'>" + duties.length + " record(s)</span><button type='button' class='btn btn-sm btn-outline' id='expDu'>Export CSV</button></div>" +
        "<div class='card stack'><strong>Incidents Report</strong><span class='text-muted'>" + incidents.length + " record(s)</span><button type='button' class='btn btn-sm btn-outline' id='expIn'>Export CSV</button></div>" +
        "</section>";
      document.getElementById("expEx").onclick = function () { downloadCsv("examinations.csv", exams, ctx.esc); };
      document.getElementById("expEl").onclick = function () { downloadCsv("eligibility.csv", eligibility, ctx.esc); };
      document.getElementById("expRe").onclick = function () { downloadCsv("results.csv", results, ctx.esc); };
      document.getElementById("expSe").onclick = function () { downloadCsv("seating.csv", seating, ctx.esc); };
      document.getElementById("expDu").onclick = function () { downloadCsv("invigilation.csv", duties, ctx.esc); };
      document.getElementById("expIn").onclick = function () { downloadCsv("incidents.csv", incidents, ctx.esc); };
      return;
    }

    // ---- 17. FEES ----
    if (mod === "Examination Fee Coordination") {
      c.innerHTML = header(mod, "Read-only examination fee view sourced from the Accountant module.", "", ctx) +
        tableHtml("Examination Fee Accounts", fees, [
          { key: "student_id", label: "Student" }, { key: "head", label: "Fee Head" },
          { key: "amount", label: "Amount (₹)" }, { key: "paid", label: "Paid (₹)" }, { key: "status", label: "Status", badge: true },
        ], ctx);
      return;
    }

    // ---- 23. BACKLOGS ----
    if (mod === "Backlog Management") {
      var backlogs = results.filter(function (r) { return Number(r.backlogs || 0) > 0; });
      c.innerHTML = header(mod, "Students with pending backlogs from semester result records.", "", ctx) +
        tableHtml("Backlog Records", backlogs, [
          { key: "student_id", label: "Student" }, { key: "semester", label: "Semester" },
          { key: "backlogs", label: "Backlogs" }, { key: "status", label: "Status", badge: true },
        ], ctx);
      return;
    }

    // ---- 24. INCIDENTS ----
    if (mod === "Examination Malpractice / Incident Records") {
      c.innerHTML = header(mod, "Log examination hall incidents and automatically escalate to Principal and HOD.",
        "<button type='button' class='btn btn-sm btn-danger' id='btnInc'>Log Incident</button>", ctx) +
        tableHtml("Incident Records", incidents, [
          { key: "id", label: "ID" }, { key: "exam_id", label: "Exam" }, { key: "room_id", label: "Room" },
          { key: "summary", label: "Summary" }, { key: "status", label: "Status", badge: true },
        ], ctx);
      document.getElementById("btnInc").onclick = openLogIncident;
      return;
    }

    // ---- 27. AUDIT HISTORY ----
    if (mod === "Examination Audit History") {
      c.innerHTML = header(mod, "Audit trail of examination actions recorded by the backend.", "", ctx) +
        tableHtml("Examination History", history, [
          { key: "id", label: "ID" }, { key: "action", label: "Action" }, { key: "actor", label: "Actor" }, { key: "timestamp", label: "Timestamp" },
        ], ctx) +
        tableHtml("System Audit Logs", auditLogs, [
          { key: "actor", label: "Actor" }, { key: "action", label: "Action" }, { key: "at", label: "Timestamp" },
        ], ctx);
      return;
    }

    // ---- MODULES WITH NO DEDICATED WRITE BACKEND YET (honest notice, no fake buttons) ----
    c.innerHTML = header(mod, "Module connected to live examination records.", "", ctx) +
      pendingNotice("Backend write API pending", "Dedicated create/update endpoints for " + mod + " are not yet implemented in backend/apps/exam_controller/api.py; showing live read-only records only.", ctx) +
      tableHtml("Related Records", (mod.indexOf("Marks") >= 0 ? marks : mod.indexOf("Recount") >= 0 ? revals : exams), [
        { key: "id", label: "ID" }, { key: "subject_code", label: "Subject" }, { key: "status", label: "Status", badge: true },
      ], ctx);
  };
})();
