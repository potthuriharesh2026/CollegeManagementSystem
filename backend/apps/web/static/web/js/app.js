/* Lightweight HTMX + CSRF helpers for server-rendered Django templates. */
(function () {
  "use strict";

  function getCookie(name) {
    var parts = document.cookie ? document.cookie.split(";") : [];
    for (var i = 0; i < parts.length; i++) {
      var c = parts[i].trim();
      if (c.indexOf(name + "=") === 0) {
        return decodeURIComponent(c.substring(name.length + 1));
      }
    }
    return "";
  }

  // Automatically attach CSRF token to all HTMX requests.
  document.addEventListener("htmx:configRequest", function (evt) {
    var token =
      (document.querySelector('meta[name="csrf-token"]') || {}).content ||
      getCookie("csrftoken");
    if (token) {
      evt.detail.headers["X-CSRFToken"] = token;
    }
  });

  // Surface HTMX HTTP errors clearly instead of failing silently.
  document.addEventListener("htmx:responseError", function (evt) {
    var target = document.getElementById("global-alert-area");
    if (!target) return;
    var status = evt.detail && evt.detail.xhr ? evt.detail.xhr.status : 0;
    var msg =
      status === 403
        ? "Access denied or security token expired. Please reload and try again."
        : status === 401
        ? "Your session has expired. Please sign in again."
        : "The request could not be completed (HTTP " + status + ").";
    var div = document.createElement("div");
    div.className = "alert-banner alert-error";
    div.setAttribute("role", "alert");
    div.textContent = msg;
    target.prepend(div);
    setTimeout(function () {
      div.remove();
    }, 6000);
  });

  // Press '/' outside inputs to jump straight to the sidebar module finder.
  document.addEventListener("keydown", function (evt) {
    if (evt.key !== "/") return;
    var tag = (evt.target && evt.target.tagName) || "";
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
    var navSearch = document.getElementById("cms-nav-search");
    if (navSearch) {
      evt.preventDefault();
      navSearch.focus();
    }
  });

  // Client-side CSV export for any visible table card.
  window.cmsExportCsv = function (btn) {
    var card = btn.closest(".cms-table-card");
    if (!card) return;
    var table = card.querySelector("table.cms-table");
    if (!table) return;
    var rows = Array.from(table.querySelectorAll("tr")).filter(function (tr) {
      return tr.style.display !== "none";
    });
    var csv = rows
      .map(function (tr) {
        return Array.from(tr.querySelectorAll("th, td"))
          .map(function (cell) {
            var txt = (cell.textContent || "").replace(/\s+/g, " ").trim();
            return '"' + txt.replace(/"/g, '""') + '"';
          })
          .join(",");
      })
      .join("\n");
    var blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    var slug = (btn.getAttribute("data-title") || "export")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/(^-|-$)/g, "");
    a.href = url;
    a.download = (slug || "export") + ".csv";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };
})();
