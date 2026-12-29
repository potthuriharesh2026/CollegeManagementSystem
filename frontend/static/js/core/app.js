/* Shared Django-Bolt Template Dashboard Controller (preserves Next.js UI & interactions) */
(function () {
  var shell = document.getElementById("cmsShell");
  if (!shell) return;

  var role = shell.dataset.role;
  var roleLabel = shell.dataset.roleLabel || "Portal";
  var apiBase = shell.dataset.apiBase;
  var modules = JSON.parse(document.getElementById("cms-modules-data").textContent || "[]");
  var endpoints = JSON.parse(document.getElementById("cms-endpoints-data").textContent || "{}");
  var activeModule = modules[0] || "Overview";
  var liveData = null;

  var ROLE_PATHS = {
    student: "/student", faculty: "/faculty", hod: "/hod", academic_admin: "/academic-admin",
    exam_controller: "/exam-controller", accountant: "/accountant", principal: "/principal",
    parent: "/parent", naac: "/naac", library: "/library", super_admin: "/super-admin",
    non_teaching_staff: "/non-teaching",
  };

  var ICONS = {
    overview: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/>',
    profile: '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
    book: '<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>',
    calendar: '<rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>',
    check: '<path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>',
    file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>',
    award: '<circle cx="12" cy="8" r="7"/><polyline points="8.21 13.89 7 23 12 20 17 23 15.79 13.88"/>',
    wallet: '<path d="M21 12V7H5a2 2 0 0 1 0-4h14v4"/><path d="M3 5v14a2 2 0 0 0 2 2h16v-5"/><path d="M18 12a2 2 0 0 0 0 4h4v-4Z"/>',
    bus: '<path d="M8 6v6"/><path d="M15 6v6"/><path d="M2 12h19.6"/><path d="M18 18h3s.5-1.7.8-2.8c.1-.4.2-.8.2-1.2 0-.4-.1-.8-.2-1.2l-1.4-5C20.1 6.8 19.1 6 18 6H4a2 2 0 0 0-2 2v10h3"/><circle cx="7" cy="18" r="2"/><path d="M9 18h5"/><circle cx="16" cy="18" r="2"/>',
    home: '<path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/>',
    bell: '<path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    chart: '<line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/>',
    shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
  };

  function iconSvg(mod) {
    var m = String(mod || "").toLowerCase();
    var p = ICONS.file;
    if (m.indexOf("overview") >= 0) p = ICONS.overview;
    else if (m.indexOf("profile") >= 0) p = ICONS.profile;
    else if (m.indexOf("attendance") >= 0) p = ICONS.check;
    else if (m.indexOf("timetable") >= 0 || m.indexOf("calendar") >= 0 || m.indexOf("leave") >= 0 || m.indexOf("session") >= 0) p = ICONS.calendar;
    else if (m.indexOf("fee") >= 0 || m.indexOf("pay") >= 0 || m.indexOf("receipt") >= 0 || m.indexOf("due") >= 0 || m.indexOf("expense") >= 0 || m.indexOf("refund") >= 0 || m.indexOf("reconcil") >= 0 || m.indexOf("finance") >= 0) p = ICONS.wallet;
    else if (m.indexOf("result") >= 0 || m.indexOf("mark") >= 0 || m.indexOf("naac") >= 0 || m.indexOf("metric") >= 0 || m.indexOf("ssr") >= 0 || m.indexOf("aqar") >= 0) p = ICONS.award;
    else if (m.indexOf("transport") >= 0) p = ICONS.bus;
    else if (m.indexOf("hostel") >= 0) p = ICONS.home;
    else if (m.indexOf("notif") >= 0 || m.indexOf("notice") >= 0) p = ICONS.bell;
    else if (m.indexOf("setting") >= 0 || m.indexOf("config") >= 0) p = ICONS.settings;
    else if (m.indexOf("student") >= 0 || m.indexOf("faculty") >= 0 || m.indexOf("user") >= 0 || m.indexOf("mentor") >= 0 || m.indexOf("parent") >= 0 || m.indexOf("children") >= 0) p = ICONS.users;
    else if (m.indexOf("report") >= 0 || m.indexOf("performance") >= 0 || m.indexOf("progress") >= 0 || m.indexOf("workload") >= 0) p = ICONS.chart;
    else if (m.indexOf("role") >= 0 || m.indexOf("audit") >= 0 || m.indexOf("health") >= 0 || m.indexOf("validat") >= 0 || m.indexOf("eligib") >= 0) p = ICONS.shield;
    else if (m.indexOf("book") >= 0 || m.indexOf("library") >= 0 || m.indexOf("subject") >= 0 || m.indexOf("course") >= 0 || m.indexOf("curriculum") >= 0 || m.indexOf("material") >= 0 || m.indexOf("lesson") >= 0 || m.indexOf("academic") >= 0) p = ICONS.book;
    return '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">' + p + "</svg>";
  }

  function esc(v) {
    return String(v === null || v === undefined ? "—" : v)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }
  function pretty(k) {
    return String(k).replace(/_/g, " ").replace(/\b\w/g, function (c) { return c.toUpperCase(); });
  }
  function initialsOf(name) {
    var parts = String(name || "U").trim().split(/\s+/).slice(0, 2);
    return parts.map(function (p) { return p.charAt(0).toUpperCase(); }).join("") || "U";
  }
  function statusClass(v) {
    var s = String(v || "").toLowerCase();
    if (["active","paid","approved","verified","issued","completed","published","cleared","eligible","present","resolved"].indexOf(s) >= 0) return "ok";
    if (["pending","partial","open","submitted","requested","draft","under review"].indexOf(s) >= 0) return "warn";
    if (["rejected","overdue","failed","cancelled","blocked","absent","shortage","unpaid"].indexOf(s) >= 0) return "err";
    return "info";
  }

  function showToast(msg) {
    var el = document.getElementById("cmsToast");
    el.textContent = msg;
    el.style.display = "flex";
    clearTimeout(window.__cmsToastTimer);
    window.__cmsToastTimer = setTimeout(function () { el.style.display = "none"; }, 3500);
  }

  function openModal(title, html) {
    document.getElementById("cmsModalTitle").textContent = title;
    document.getElementById("cmsModalBody").innerHTML = html;
    document.getElementById("cmsModalBackdrop").style.display = "flex";
  }
  function closeModal() {
    document.getElementById("cmsModalBackdrop").style.display = "none";
  }

  // Verify auth & role RBAC
  var user = window.cmsApi.getUser();
  var token = window.cmsApi.getToken();
  if (!user || !token) {
    window.location.href = "/login";
    return;
  }
  if (user.role !== role) {
    window.location.href = ROLE_PATHS[user.role] || "/login";
    return;
  }

  var displayName = user.name || "User";
  var displayEmail = user.email || "";
  document.getElementById("cmsSidebarUserName").textContent = displayName;
  document.getElementById("cmsSidebarUser").textContent = displayEmail;
  document.getElementById("cmsTopbarName").textContent = displayName;
  document.getElementById("cmsTopbarAvatar").textContent = initialsOf(displayName);
  document.getElementById("cmsDropName").textContent = displayName;
  document.getElementById("cmsDropEmail").textContent = displayEmail;

  // Populate sidebar icons
  document.querySelectorAll(".cms-nav-item").forEach(function (btn) {
    var iconEl = btn.querySelector(".cms-nav-icon");
    if (iconEl) iconEl.innerHTML = iconSvg(btn.dataset.module);
  });

  // Restore desktop sidebar collapsed state
  var collapseKey = "cms_sidebar_collapsed";
  if (localStorage.getItem(collapseKey) === "1") {
    shell.classList.add("sidebar-collapsed");
  }

  function setMobileMenu(open) {
    document.getElementById("cmsSidebar").classList.toggle("open", open);
    document.getElementById("cmsSidebarOverlay").classList.toggle("open", open);
  }

  function renderSkeleton() {
    document.getElementById("cmsContent").innerHTML =
      "<div class='stack'>" +
      "<div class='card'><div class='skeleton' style='width:42%;height:26px;margin-bottom:10px;'></div><div class='skeleton' style='width:68%;'></div></div>" +
      "<div class='kpi-grid'>" +
      [1, 2, 3, 4].map(function () {
        return "<div class='kpi-card'><div class='skeleton' style='width:50%;'></div><div class='skeleton' style='width:35%;height:26px;'></div></div>";
      }).join("") +
      "</div></div>";
  }

  function renderTable(title, rows) {
    if (!rows.length) {
      return "<section class='card'><h2 class='section-title'>" + esc(title) + "</h2><p class='text-muted' style='margin:6px 0 0;'>No records found.</p></section>";
    }
    var keys = Object.keys(rows[0]).filter(function (k) { return typeof rows[0][k] !== "object" || rows[0][k] === null; }).slice(0, 7);
    var head = keys.map(function (k) { return "<th>" + esc(pretty(k)) + "</th>"; }).join("");
    var body = rows.slice(0, 50).map(function (r) {
      return "<tr data-searchable='1'>" + keys.map(function (k) {
        var val = r[k];
        if (k.indexOf("status") >= 0) return "<td><span class='pill " + statusClass(val) + "'>" + esc(val) + "</span></td>";
        return "<td>" + esc(val) + "</td>";
      }).join("") + "</tr>";
    }).join("");
    return "<section class='card'><div class='row' style='margin-bottom:12px;'><h2 class='section-title'>" + esc(title) +
      "</h2><span class='badge tabular'>" + rows.length + " records</span></div><div class='table-wrap'><table><thead><tr>" +
      head + "</tr></thead><tbody>" + body + "</tbody></table></div></section>";
  }

  function applySearchFilter() {
    var q = (document.getElementById("cmsSearchInput").value || "").trim().toLowerCase();
    document.querySelectorAll("#cmsContent tr[data-searchable='1']").forEach(function (tr) {
      tr.style.display = !q || tr.textContent.toLowerCase().indexOf(q) >= 0 ? "" : "none";
    });
  }

  function renderView(payload) {
    var container = document.getElementById("cmsContent");
    if (!payload) {
      renderSkeleton();
      return;
    }

    var ay = payload.academic_year || (payload.student && payload.student.academic_year);
    if (ay) document.getElementById("cmsAyPill").textContent = "AY " + ay;

    // Allow notifications badge update from any dashboard or custom renderer
    var notifs = payload.notifications || payload.announcements || payload.notices || [];
    if (Array.isArray(notifs)) {
      var badge = document.getElementById("cmsNotifCount");
      var list = document.getElementById("cmsNotifList");
      badge.textContent = String(notifs.length);
      badge.style.display = notifs.length > 0 ? "grid" : "none";
      list.innerHTML = notifs.length ? notifs.map(function (n) {
        return "<button type='button' class='list-item' style='margin-bottom:6px;flex-direction:column;align-items:flex-start;gap:2px;'>" +
          "<strong style='font-size:12.5px;color:var(--color-text);'>" + esc(n.title) + "</strong>" +
          "<span class='text-muted' style='font-size:12px;'>" + esc(n.message) + "</span></button>";
      }).join("") : "<p class='text-muted' style='padding:10px;margin:0;'>No notifications.</p>";
      list.querySelectorAll("button").forEach(function (b) {
        b.onclick = function () {
          closeDropdowns();
          var nMod = modules.find(function (m) { return m.toLowerCase().indexOf("notif") >= 0; });
          if (nMod) loadModule(nMod);
        };
      });
    }

    if (typeof window.cmsModuleRenderer === "function") {
      window.cmsModuleRenderer(activeModule, payload, {
        container: container,
        esc: esc,
        pretty: pretty,
        statusClass: statusClass,
        openModal: openModal,
        closeModal: closeModal,
        showToast: showToast,
        navigate: loadModule,
        refresh: function () { return loadModule(activeModule); },
        applySearchFilter: applySearchFilter,
        roleLabel: roleLabel,
      });
      applySearchFilter();
      return;
    }

    var html = "<div class='cms-page-head'><div><h1 class='page-title'>" + esc(activeModule) +
      "</h1><p class='text-muted' style='margin:2px 0 0;'>" + esc(activeModule) + " module of the " + esc(roleLabel) +
      " dashboard.</p></div><span class='badge'>Live Data</span></div>";

    if (payload.kpis && typeof payload.kpis === "object") {
      html += "<div class='kpi-grid'>" + Object.keys(payload.kpis).map(function (k) {
        return "<div class='kpi-card'><div class='kpi-top'><span class='kpi-label'>" + esc(pretty(k)) +
          "</span></div><div class='kpi-value tabular'>" + esc(payload.kpis[k]) + "</div></div>";
      }).join("") + "</div>";
    }

    var arrKeys = Object.keys(payload).filter(function (k) { return Array.isArray(payload[k]); });
    if (arrKeys.length > 0) {
      html += "<div class='stack' style='gap:16px;'>" + arrKeys.map(function (k) {
        return renderTable(pretty(k), payload[k]);
      }).join("") + "</div>";
    } else {
      var kv = Object.keys(payload).filter(function (k) { return typeof payload[k] !== "object"; });
      html += "<section class='card'><div class='kv-grid'>" + kv.map(function (k) {
        return "<div><div class='kv-key'>" + esc(pretty(k)) + "</div><div class='kv-val'>" + esc(payload[k]) + "</div></div>";
      }).join("") + "</div></section>";
    }
    container.innerHTML = html;
    applySearchFilter();
  }

  async function loadModule(mod) {
    activeModule = mod;
    document.getElementById("cmsActiveModuleLabel").textContent = mod;
    document.querySelectorAll(".cms-nav-item").forEach(function (b) {
      b.classList.toggle("active", b.dataset.module === mod);
    });
    setMobileMenu(false);
    renderSkeleton();
    var ep = endpoints[mod] || apiBase;
    try {
      liveData = await window.cmsApi.fetch(ep);
      renderView(liveData);
    } catch (ex) {
      document.getElementById("cmsContent").innerHTML = "<div class='alert alert-err'>" + esc(ex.message) + "</div>";
    }
  }

  async function handleLogout() {
    try { await window.cmsApi.fetch("/api/auth/logout", { method: "POST" }); } catch (e) {}
    window.cmsApi.clearSession();
    window.location.href = "/login";
  }

  var notifDrawer = document.getElementById("cmsNotifDrawer");
  var notifBtn = document.getElementById("cmsNotifBtn");
  var profileDrop = document.getElementById("cmsProfileDropdown");
  var profileTrigger = document.getElementById("cmsProfileTrigger");

  function closeDropdowns() {
    notifDrawer.style.display = "none";
    notifBtn.setAttribute("aria-expanded", "false");
    profileDrop.style.display = "none";
    profileTrigger.setAttribute("aria-expanded", "false");
  }

  document.querySelectorAll(".cms-nav-item").forEach(function (btn) {
    btn.onclick = function () { loadModule(btn.dataset.module); };
  });

  document.getElementById("cmsSearchInput").addEventListener("input", applySearchFilter);
  document.getElementById("cmsRefreshBtn").onclick = function () { loadModule(activeModule); showToast("Data refreshed."); };
  document.getElementById("cmsSignOutBtn").onclick = handleLogout;
  document.getElementById("cmsDropLogoutBtn").onclick = handleLogout;
  document.getElementById("cmsModalClose").onclick = closeModal;
  document.getElementById("cmsModalBackdrop").onclick = function (e) { if (e.target.id === "cmsModalBackdrop") closeModal(); };

  notifBtn.onclick = function (e) {
    e.stopPropagation();
    var show = notifDrawer.style.display === "none";
    closeDropdowns();
    notifDrawer.style.display = show ? "block" : "none";
    notifBtn.setAttribute("aria-expanded", show ? "true" : "false");
  };
  document.getElementById("cmsCloseNotifBtn").onclick = closeDropdowns;

  profileTrigger.onclick = function (e) {
    e.stopPropagation();
    var show = profileDrop.style.display === "none";
    closeDropdowns();
    profileDrop.style.display = show ? "block" : "none";
    profileTrigger.setAttribute("aria-expanded", show ? "true" : "false");
  };

  document.addEventListener("click", function (e) {
    if (!e.target.closest(".cms-notif-wrap") && !e.target.closest(".cms-profile-wrap")) {
      closeDropdowns();
    }
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") { closeDropdowns(); closeModal(); setMobileMenu(false); }
  });

  document.getElementById("cmsProfileBtn").onclick = function () {
    closeDropdowns();
    var u = window.cmsApi.getUser() || {};
    openModal("My Profile", "<div class='kv-grid'>" +
      "<div><div class='kv-key'>Name</div><div class='kv-val'>" + esc(u.name) + "</div></div>" +
      "<div><div class='kv-key'>Email</div><div class='kv-val'>" + esc(u.email) + "</div></div>" +
      "<div><div class='kv-key'>Role</div><div class='kv-val'>" + esc(roleLabel) + "</div></div>" +
      "<div><div class='kv-key'>Status</div><div class='kv-val'><span class='pill ok'>Active</span></div></div></div>");
  };

  document.getElementById("cmsResetPwBtn").onclick = function () {
    closeDropdowns();
    openModal("Reset Password",
      "<form id='pwResetForm' class='stack' style='gap:12px;'>" +
      "<div class='field'><label>Current Password</label><input id='pwOld' type='password' required /></div>" +
      "<div class='field'><label>New Password (min 6 chars)</label><input id='pwNew' type='password' minlength='6' required /></div>" +
      "<div class='row' style='justify-content:flex-end;gap:8px;'><button type='submit' class='btn btn-primary'>Update Password</button></div></form>");
    document.getElementById("pwResetForm").onsubmit = async function (e) {
      e.preventDefault();
      try {
        var r = await window.cmsApi.fetch("/api/auth/reset-password", {
          method: "POST",
          body: JSON.stringify({
            current_password: document.getElementById("pwOld").value,
            new_password: document.getElementById("pwNew").value,
          }),
        });
        if (r && r.ok) { closeModal(); showToast("Password updated successfully."); }
        else showToast((r && r.error) || "Password reset failed.");
      } catch (ex) { showToast(ex.message); }
    };
  };

  document.getElementById("cmsSettingsBtn").onclick = function () {
    closeDropdowns();
    var sMod = modules.find(function (m) { return m.toLowerCase().indexOf("setting") >= 0; });
    if (sMod) loadModule(sMod);
    else document.getElementById("cmsProfileBtn").click();
  };

  document.getElementById("cmsCollapseBtn").onclick = function () {
    var collapsed = shell.classList.toggle("sidebar-collapsed");
    localStorage.setItem(collapseKey, collapsed ? "1" : "0");
  };
  document.getElementById("cmsMobileMenuBtn").onclick = function () { setMobileMenu(true); };
  document.getElementById("cmsSidebarOverlay").onclick = function () { setMobileMenu(false); };

  loadModule(activeModule);
})();
