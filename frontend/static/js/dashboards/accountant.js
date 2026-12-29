/* Accountant Dashboard — Vanilla JS module renderer (zero React/Next.js)
 * Reuses CMS design tokens & classes from main.css and calls live Django-Bolt APIs.
 * Compatible with all 8 Accountant endpoints in both local and remote backends.
 */
(function () {
  function inr(n) {
    var v = Number(n || 0);
    return "₹" + v.toLocaleString("en-IN");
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

  function categoryBars(cats, ctx) {
    if (!cats || !cats.length) return "<p class='text-muted' style='margin:0;'>No category data.</p>";
    var maxVal = Math.max.apply(null, cats.map(function (x) { return (Number(x.collected || 0) + Number(x.outstanding || 0)) || 1; }));
    return "<div class='stack' style='gap:12px;'>" + cats.map(function (cat) {
      var col = Number(cat.collected || 0);
      var out = Number(cat.outstanding || 0);
      var tot = col + out || 1;
      var pctCol = Math.round((col / maxVal) * 100);
      var rate = Math.round((col / tot) * 100);
      return "<div><div class='row' style='margin-bottom:4px;'>" +
        "<strong style='font-size:13px;'>" + ctx.esc(cat.category) + "</strong>" +
        "<span class='text-muted tabular' style='font-size:12px;'>Collected " + inr(col) + " · Due " + inr(out) + " (" + rate + "%)</span></div>" +
        "<div style='height:10px;border-radius:999px;background:var(--color-border);overflow:hidden;'>" +
        "<div style='height:100%;width:" + pctCol + "%;background:var(--color-accent);border-radius:999px;'></div></div></div>";
    }).join("") + "</div>";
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

  function tableHtml(title, rows, cols, ctx, extraAction, rowActionFn) {
    if (!rows || !rows.length) {
      return "<section class='card'><div class='row' style='margin-bottom:6px;'><h2 class='section-title'>" +
        ctx.esc(title) + "</h2>" + (extraAction || "") + "</div><p class='text-muted' style='margin:0;'>No records available.</p></section>";
    }
    var head = cols.map(function (c) { return "<th>" + ctx.esc(c.label) + "</th>"; }).join("") + (rowActionFn ? "<th>Actions</th>" : "");
    var body = rows.map(function (r) {
      return "<tr data-searchable='1'>" + cols.map(function (c) {
        var val = typeof c.render === "function" ? c.render(r) : r[c.key];
        if (c.badge) return "<td><span class='pill " + ctx.statusClass(val) + "'>" + ctx.esc(val) + "</span></td>";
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
      "<form id='accModalForm' class='stack' style='gap:12px;'>" + fieldsHtml +
      "<div class='row' style='justify-content:flex-end;gap:8px;margin-top:4px;'>" +
      "<button type='button' class='btn' id='accModalCancel'>Cancel</button>" +
      "<button type='submit' class='btn btn-primary' id='accModalSubmit'>" + ctx.esc(submitLabel || "Save") + "</button></div></form>");
    document.getElementById("accModalCancel").onclick = ctx.closeModal;
    document.getElementById("accModalForm").onsubmit = async function (e) {
      e.preventDefault();
      var btn = document.getElementById("accModalSubmit");
      btn.disabled = true;
      btn.textContent = "Saving...";
      try { await onSubmit(new FormData(e.target)); }
      finally { btn.disabled = false; btn.textContent = submitLabel || "Save"; }
    };
  }

  window.cmsModuleRenderer = function (mod, payload, ctx) {
    var kpis = payload.kpis || {};
    var cats = payload.categories || [];
    var fees = payload.fees || [];
    var txns = payload.transactions || [];
    var expenses = payload.expenses || [];
    var payroll = payload.payroll || [];
    var budgets = payload.budget_requests || [];
    var concessions = payload.concessions || [];
    var feeCfg = payload.fee_config || {};
    var inst = payload.institution || {};
    var c = ctx.container;

    function openEditFeeStructure() {
      var fields = [
        ["tuition_fee", "Tuition Fee (₹)"],
        ["admission_fee", "Admission Fee (₹)"],
        ["examination_theory_fee", "Exam Theory Fee (₹)"],
        ["examination_practical_fee", "Exam Practical Fee (₹)"],
        ["transport_fee", "Transport Fee (₹)"],
        ["hostel_fee", "Hostel Fee (₹)"],
        ["library_fine_per_day", "Library Fine / Day (₹)"],
        ["late_fee", "Late Fee (₹)"],
      ];
      var html = "<div class='form-grid'>" + fields.map(function (f) {
        return "<div class='field'><label>" + f[1] + "</label><input name='" + f[0] + "' type='number' min='0' value='" + ctx.esc(feeCfg[f[0]] != null ? feeCfg[f[0]] : "") + "' /></div>";
      }).join("") + "</div>" +
      "<div class='form-grid'><div class='field'><label>Payment Gateway</label><input name='gateway_name' value='" + ctx.esc(feeCfg.gateway_name || "") + "' /></div>" +
      "<div class='field'><label>Allow Partial Payment</label><select name='allow_partial_default'>" +
      "<option value='true'" + (feeCfg.allow_partial_default ? " selected" : "") + ">Enabled</option>" +
      "<option value='false'" + (!feeCfg.allow_partial_default ? " selected" : "") + ">Disabled</option></select></div></div>";

      openFormModal("Edit Fee Structure", html, function (fd) {
        var body = { allow_partial_default: fd.get("allow_partial_default") === "true" };
        fields.forEach(function (f) {
          var v = fd.get(f[0]);
          if (v !== "") body[f[0]] = Number(v);
        });
        if (fd.get("gateway_name")) body.gateway_name = fd.get("gateway_name");
        return apiCall("/api/accountant/fee-structure", "PATCH", body, ctx, "Fee structure updated & exam fees synced.");
      }, "Save Fee Structure", ctx);
    }

    function openRecordExpense() {
      openFormModal("Record Institutional Expense",
        "<div class='field'><label>Category</label><select name='category'><option>Infrastructure</option><option>Utilities</option><option>Laboratory</option><option>Events</option><option>Maintenance</option><option>Other</option></select></div>" +
        "<div class='field'><label>Title</label><input name='title' placeholder='e.g. Lab Equipment Maintenance' required /></div>" +
        "<div class='field'><label>Amount (₹)</label><input name='amount' type='number' min='1' required /></div>",
        function (fd) {
          return apiCall("/api/accountant/expenses", "POST", {
            category: fd.get("category"), title: fd.get("title"), amount: Number(fd.get("amount")),
          }, ctx, "Expense recorded & Principal/HOD notified.");
        }, "Record Expense", ctx);
    }

    function openReversePayment(defaultFeeId) {
      openFormModal("Reverse Payment (Audit-Safe Entry)",
        "<div class='field'><label>Fee ID</label><input name='fee_id' value='" + ctx.esc(defaultFeeId || "") + "' placeholder='e.g. FEE-1' required /></div>" +
        "<div class='field'><label>Amount to Reverse (₹, optional = full paid amount)</label><input name='amount' type='number' min='1' /></div>" +
        "<div class='field'><label>Reason (min 5 characters)</label><textarea name='reason' minlength='5' required placeholder='Reason for reversal...'></textarea></div>",
        function (fd) {
          var body = { fee_id: fd.get("fee_id"), reason: fd.get("reason") };
          if (fd.get("amount")) body.amount = Number(fd.get("amount"));
          return apiCall("/api/accountant/payments/reverse", "POST", body, ctx, "Reversal entry recorded (original entry preserved).");
        }, "Record Reversal", ctx);
    }

    function wireFeeActions() {
      c.querySelectorAll("[data-verify-fee]").forEach(function (b) {
        b.onclick = function () {
          var id = b.dataset.verifyFee;
          if (confirm("Mark fee " + id + " as fully paid & verified?")) {
            apiCall("/api/accountant/fees/" + id + "/verify", "POST", {}, ctx, "Payment verified & connected dashboards notified.");
          }
        };
      });
      c.querySelectorAll("[data-rev-fee]").forEach(function (b) {
        b.onclick = function () { openReversePayment(b.dataset.revFee); };
      });
    }

    function bindNav() {
      c.querySelectorAll("[data-nav]").forEach(function (el) { el.onclick = function () { ctx.navigate(el.dataset.nav); }; });
    }

    // ---- 1. FINANCIAL OVERVIEW ----
    if (mod === "Financial Overview") {
      var col = Number(kpis.total_collection || 0);
      var due = Number(kpis.outstanding_dues || 0);
      var rate = Number(kpis.collection_rate_pct || 0);
      var exp = Number(kpis.total_expenses || 0);
      var payTot = Number(kpis.payroll_total || 0);
      var payDisb = payroll.filter(function (p) { return String(p.status).toLowerCase() === "disbursed"; }).reduce(function (a, b) { return a + Number(b.gross || 0); }, 0);
      var payPct = payTot ? (payDisb / payTot) * 100 : 0;
      var expPct = col ? Math.min(100, (exp / col) * 100) : 0;

      c.innerHTML =
        "<section class='cms-welcome-card'><div class='row'>" +
        "<div><h1 class='page-title'>Welcome back, Accountant</h1>" +
        "<p class='text-muted' style='margin:4px 0 0;'>Accounts Department · Academic Year " + ctx.esc(inst.academic_year || "2026-27") + "</p></div>" +
        "<span class='pill ok'>Collection Rate: " + rate + "%</span></div>" +
        "<div class='row' style='margin-top:14px;gap:8px;justify-content:flex-start;'>" +
        "<button type='button' class='btn btn-sm btn-primary' id='qaFeeStruct'>Edit Fee Structure</button>" +
        "<button type='button' class='btn btn-sm btn-outline' id='qaExpense'>Record Expense</button>" +
        "<button type='button' class='btn btn-sm btn-outline' id='qaReverse'>Reverse Payment</button>" +
        "<button type='button' class='btn btn-sm btn-outline' data-nav='Outstanding Dues'>View Dues</button>" +
        "<button type='button' class='btn btn-sm btn-outline' data-nav='Payroll'>Manage Payroll</button></div></section>" +
        "<section class='kpi-grid'>" +
        kpi("Total Collection", inr(col), "Verified fees", "Payment Collection", ctx) +
        kpi("Outstanding Dues", inr(due), "Pending balance", "Outstanding Dues", ctx) +
        kpi("Collection Rate", rate + "%", "Demand vs collected", "Financial Reports", ctx) +
        kpi("Pending Transactions", kpis.pending_transactions || 0, "Awaiting verification", "Payment Collection", ctx) +
        kpi("Total Expenses", inr(exp), expenses.length + " record(s)", "Expenses", ctx) +
        kpi("Payroll Total", inr(payTot), payroll.length + " employee(s)", "Payroll", ctx) +
        kpi("Budget Approved", inr(kpis.budget_approved || 0), "Current year", null, ctx) +
        kpi("Budget Pending", inr(kpis.budget_pending || 0), "Awaiting approval", null, ctx) +
        "</section>" +
        "<section class='grid-3'>" +
        donut(rate, "var(--color-success)", "Fee Collection Progress", inr(col) + " collected · " + inr(due) + " due") +
        donut(expPct, "var(--color-warning)", "Expenses vs Collection", inr(exp) + " recorded expenses") +
        donut(payPct, "var(--color-accent)", "Payroll Disbursed", inr(payDisb) + " of " + inr(payTot)) +
        "</section>" +
        "<section class='grid-2'>" +
        "<div class='card'><h2 class='section-title' style='margin-bottom:14px;'>Collection by Fee Category</h2>" + categoryBars(cats, ctx) + "</div>" +
        tableHtml("Recent Transactions", txns.slice(0, 6), [
          { key: "id", label: "Ref" }, { key: "category", label: "Category" },
          { key: "amount", label: "Amount", money: true }, { key: "status", label: "Status", badge: true },
        ], ctx, "<button type='button' class='btn btn-sm' data-nav='Receipts'>View All</button>") +
        "</section>";

      document.getElementById("qaFeeStruct").onclick = openEditFeeStructure;
      document.getElementById("qaExpense").onclick = openRecordExpense;
      document.getElementById("qaReverse").onclick = function () { openReversePayment(""); };
      bindNav();
      return;
    }

    // ---- 2. FEE STRUCTURE ----
    if (mod === "Fee Structure Management") {
      var kv = Object.keys(feeCfg).map(function (k) {
        return "<div><div class='kv-key'>" + ctx.esc(ctx.pretty(k)) + "</div><div class='kv-val tabular'>" +
          ctx.esc(typeof feeCfg[k] === "number" && k.indexOf("fee") >= 0 ? inr(feeCfg[k]) : feeCfg[k]) + "</div></div>";
      }).join("");
      c.innerHTML = header(mod, "Changes automatically sync exam fees to the Examination Controller & notify connected portals.",
        "<button type='button' class='btn btn-sm btn-primary' id='btnEditFS'>Edit Fee Structure</button>", ctx) +
        "<section class='card'><div class='kv-grid'>" + (kv || "<p class='text-muted'>No fee config found.</p>") + "</div></section>" +
        "<section class='card'><h2 class='section-title' style='margin-bottom:14px;'>Category-wise Summary</h2>" + categoryBars(cats, ctx) + "</section>";
      document.getElementById("btnEditFS").onclick = openEditFeeStructure;
      return;
    }

    // ---- 3. STUDENT FEE ACCOUNTS / 4. PAYMENT COLLECTION / 6. OUTSTANDING DUES ----
    if (mod === "Student Fee Accounts" || mod === "Payment Collection" || mod === "Outstanding Dues") {
      var list = mod === "Outstanding Dues"
        ? fees.filter(function (f) { return Number(f.amount || 0) - Number(f.paid || 0) > 0; })
        : fees;
      c.innerHTML = header(mod, "Verify pending payments to auto-update Student, Parent, and Examination Controller eligibility.",
        "<button type='button' class='btn btn-sm btn-outline' id='btnExpFees'>Export CSV</button>", ctx) +
        tableHtml(mod, list, [
          { key: "id", label: "Fee ID" }, { key: "student_id", label: "Student" }, { key: "head", label: "Fee Head" },
          { key: "amount", label: "Total", money: true }, { key: "paid", label: "Paid", money: true },
          { key: "due", label: "Balance", money: true, render: function (r) { return Number(r.amount || 0) - Number(r.paid || 0); } },
          { key: "status", label: "Status", badge: true },
        ], ctx, null, function (r) {
          var bal = Number(r.amount || 0) - Number(r.paid || 0);
          var btns = "";
          if (bal > 0) btns += "<button type='button' class='btn btn-sm btn-primary' data-verify-fee='" + ctx.esc(r.id) + "'>Verify Paid</button> ";
          if (Number(r.paid || 0) > 0) btns += "<button type='button' class='btn btn-sm btn-outline' data-rev-fee='" + ctx.esc(r.id) + "'>Reverse</button>";
          return btns || "<span class='text-muted'>—</span>";
        }) +
        (mod === "Payment Collection" ? tableHtml("Recent Transactions", txns.slice(0, 10), [
          { key: "id", label: "Ref" }, { key: "student_id", label: "Student" }, { key: "category", label: "Category" },
          { key: "amount", label: "Amount", money: true }, { key: "method", label: "Method" }, { key: "status", label: "Status", badge: true },
        ], ctx) : "");
      document.getElementById("btnExpFees").onclick = function () { downloadCsv("fees-" + mod.toLowerCase().replace(/\s+/g, "-") + ".csv", list); };
      wireFeeActions();
      return;
    }

    // ---- 5. RECEIPTS ----
    if (mod === "Receipts") {
      c.innerHTML = header(mod, "Preview and print official transaction receipts.",
        "<button type='button' class='btn btn-sm btn-outline' id='btnExpTxn'>Export CSV</button>", ctx) +
        tableHtml("Transactions & Receipts", txns, [
          { key: "id", label: "Receipt / Ref" }, { key: "student_id", label: "Student" }, { key: "category", label: "Category" },
          { key: "amount", label: "Amount", money: true }, { key: "method", label: "Method" },
          { key: "date", label: "Date" }, { key: "status", label: "Status", badge: true },
        ], ctx, null, function (r) {
          return "<button type='button' class='btn btn-sm btn-outline' data-rcpt='" + ctx.esc(r.id) + "'>Preview</button>";
        });
      document.getElementById("btnExpTxn").onclick = function () { downloadCsv("transactions.csv", txns); };
      c.querySelectorAll("[data-rcpt]").forEach(function (b) {
        b.onclick = function () {
          var t = txns.find(function (x) { return x.id === b.dataset.rcpt; }) || {};
          ctx.openModal("Payment Receipt — " + (t.id || ""),
            "<div class='kv-grid'>" + Object.keys(t).filter(function (k) { return typeof t[k] !== "object"; }).map(function (k) {
              return "<div><div class='kv-key'>" + ctx.esc(ctx.pretty(k)) + "</div><div class='kv-val'>" + ctx.esc(k === "amount" ? inr(t[k]) : t[k]) + "</div></div>";
            }).join("") + "</div><div class='row' style='justify-content:flex-end;margin-top:14px;'><button type='button' class='btn btn-primary btn-sm' onclick='window.print()'>Print Receipt</button></div>");
        };
      });
      return;
    }

    // ---- 7. FEE CONCESSIONS ----
    if (mod === "Fee Concessions") {
      c.innerHTML = header(mod, "Scholarship and fee concession records.", "", ctx) +
        "<div class='alert alert-info'><strong>Backend write API pending:</strong> Dedicated concession approval endpoint is not yet implemented; showing live welfare records read-only.</div>" +
        tableHtml("Concessions / Welfare Cases", concessions, [
          { key: "id", label: "ID" }, { key: "student_id", label: "Student" }, { key: "type", label: "Type" },
          { key: "amount", label: "Amount", money: true }, { key: "status", label: "Status", badge: true },
        ], ctx);
      return;
    }

    // ---- 8. REFUND MANAGEMENT ----
    if (mod === "Refund Management") {
      var revs = txns.filter(function (t) { return Number(t.amount || 0) < 0 || String(t.method || "").toLowerCase().indexOf("revers") >= 0; });
      c.innerHTML = header(mod, "Audit-safe payment reversals — original payment records are never deleted.",
        "<button type='button' class='btn btn-sm btn-primary' id='btnNewRev'>Reverse Payment</button>", ctx) +
        tableHtml("Reversal Entries", revs, [
          { key: "id", label: "Reversal ID" }, { key: "fee_id", label: "Fee ID" }, { key: "student_id", label: "Student" },
          { key: "amount", label: "Amount", money: true }, { key: "reason", label: "Reason" }, { key: "date", label: "Date" },
        ], ctx) +
        tableHtml("Paid Fee Accounts Eligible for Reversal", fees.filter(function (f) { return Number(f.paid || 0) > 0; }), [
          { key: "id", label: "Fee ID" }, { key: "student_id", label: "Student" }, { key: "head", label: "Fee Head" },
          { key: "paid", label: "Paid", money: true }, { key: "status", label: "Status", badge: true },
        ], ctx, null, function (r) {
          return "<button type='button' class='btn btn-sm btn-outline' data-rev-fee='" + ctx.esc(r.id) + "'>Reverse</button>";
        });
      document.getElementById("btnNewRev").onclick = function () { openReversePayment(""); };
      wireFeeActions();
      return;
    }

    // ---- 9. PAYROLL ----
    if (mod === "Payroll") {
      c.innerHTML = header(mod, "Disburse staff salaries and notify Principal & Faculty.",
        "<button type='button' class='btn btn-sm btn-outline' id='btnExpPay'>Export CSV</button>", ctx) +
        tableHtml("Payroll Records", payroll, [
          { key: "id", label: "ID" }, { key: "employee_id", label: "Employee" }, { key: "month", label: "Month" },
          { key: "gross", label: "Gross", money: true }, { key: "net", label: "Net", money: true }, { key: "status", label: "Status", badge: true },
        ], ctx, null, function (r) {
          if (String(r.status).toLowerCase() === "disbursed") return "<span class='pill ok'>Done</span>";
          return "<button type='button' class='btn btn-sm btn-primary' data-disb='" + ctx.esc(r.id) + "'>Disburse</button>";
        });
      document.getElementById("btnExpPay").onclick = function () { downloadCsv("payroll.csv", payroll); };
      c.querySelectorAll("[data-disb]").forEach(function (b) {
        b.onclick = function () {
          var id = b.dataset.disb;
          if (confirm("Disburse payroll " + id + "?")) {
            apiCall("/api/accountant/payroll/" + id + "/disburse", "POST", {}, ctx, "Payroll " + id + " disbursed.");
          }
        };
      });
      return;
    }

    // ---- 10. EXPENSES ----
    if (mod === "Expenses") {
      c.innerHTML = header(mod, "Track and record institutional expenses.",
        "<button type='button' class='btn btn-sm btn-outline' id='btnExpEx'>Export CSV</button>" +
        "<button type='button' class='btn btn-sm btn-primary' id='btnAddEx'>Record Expense</button>", ctx) +
        tableHtml("Recorded Expenses", expenses, [
          { key: "id", label: "ID" }, { key: "category", label: "Category" }, { key: "title", label: "Title" },
          { key: "amount", label: "Amount", money: true }, { key: "date", label: "Date" }, { key: "status", label: "Status", badge: true },
        ], ctx);
      document.getElementById("btnAddEx").onclick = openRecordExpense;
      document.getElementById("btnExpEx").onclick = function () { downloadCsv("expenses.csv", expenses); };
      return;
    }

    // ---- 11. RECONCILIATION ----
    if (mod === "Reconciliation") {
      var ver = txns.filter(function (t) { return String(t.status).toLowerCase() === "verified"; }).length;
      var pen = txns.filter(function (t) { return String(t.status).toLowerCase() === "pending"; }).length;
      c.innerHTML = header(mod, "Compare verified vs pending transactions.", "", ctx) +
        "<div class='alert alert-info'><strong>Backend bank-import pending:</strong> Automated bank statement matching API is not yet implemented; showing live transaction status summary.</div>" +
        "<section class='kpi-grid'>" +
        kpi("Total Transactions", txns.length, "", null, ctx) +
        kpi("Verified", ver, "Matched & settled", null, ctx) +
        kpi("Pending", pen, "Awaiting verification", null, ctx) +
        "</section>" +
        tableHtml("Transaction Ledger", txns, [
          { key: "id", label: "Ref" }, { key: "student_id", label: "Student" }, { key: "category", label: "Category" },
          { key: "amount", label: "Amount", money: true }, { key: "status", label: "Status", badge: true }, { key: "date", label: "Date" },
        ], ctx);
      return;
    }

    // ---- 12. FINANCIAL REPORTS ----
    c.innerHTML = header(mod, "Export live financial datasets to CSV.", "", ctx) +
      "<section class='grid-3'>" +
      "<div class='card stack'><strong>Fee Accounts</strong><span class='text-muted'>" + fees.length + " record(s)</span><button type='button' class='btn btn-sm btn-outline' id='rFees'>Export CSV</button></div>" +
      "<div class='card stack'><strong>Transactions</strong><span class='text-muted'>" + txns.length + " record(s)</span><button type='button' class='btn btn-sm btn-outline' id='rTxns'>Export CSV</button></div>" +
      "<div class='card stack'><strong>Expenses</strong><span class='text-muted'>" + expenses.length + " record(s)</span><button type='button' class='btn btn-sm btn-outline' id='rExp'>Export CSV</button></div>" +
      "<div class='card stack'><strong>Payroll</strong><span class='text-muted'>" + payroll.length + " record(s)</span><button type='button' class='btn btn-sm btn-outline' id='rPay'>Export CSV</button></div>" +
      "<div class='card stack'><strong>Budgets</strong><span class='text-muted'>" + budgets.length + " record(s)</span><button type='button' class='btn btn-sm btn-outline' id='rBud'>Export CSV</button></div>" +
      "</section>" +
      "<section class='card'><h2 class='section-title' style='margin-bottom:14px;'>Collection by Category</h2>" + categoryBars(cats, ctx) + "</section>";
    document.getElementById("rFees").onclick = function () { downloadCsv("fee-accounts.csv", fees); };
    document.getElementById("rTxns").onclick = function () { downloadCsv("transactions.csv", txns); };
    document.getElementById("rExp").onclick = function () { downloadCsv("expenses.csv", expenses); };
    document.getElementById("rPay").onclick = function () { downloadCsv("payroll.csv", payroll); };
    document.getElementById("rBud").onclick = function () { downloadCsv("budgets.csv", budgets); };
  };
})();
