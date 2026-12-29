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
})();
