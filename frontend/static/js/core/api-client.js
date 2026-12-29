/* Vanilla JS API client for Django-Bolt CMS Templates (no React/Next.js) */
(function () {
  var TOKEN_KEY = "cms_token";
  var USER_KEY = "cms_user";

  function getToken() {
    return sessionStorage.getItem(TOKEN_KEY) || localStorage.getItem(TOKEN_KEY) || "";
  }
  function getUser() {
    try {
      var raw = sessionStorage.getItem(USER_KEY) || localStorage.getItem(USER_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (e) {
      return null;
    }
  }
  function setSession(token, user) {
    sessionStorage.setItem(TOKEN_KEY, token);
    sessionStorage.setItem(USER_KEY, JSON.stringify(user));
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  }
  function clearSession() {
    sessionStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(USER_KEY);
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  }

  async function apiFetch(path, options) {
    options = options || {};
    var headers = Object.assign({ "Content-Type": "application/json" }, options.headers || {});
    var tok = getToken();
    if (tok) headers["Authorization"] = "Bearer " + tok;
    var res = await fetch(path, Object.assign({}, options, { headers: headers }));
    var data = await res.json().catch(function () { return {}; });
    if (res.status === 401 || (data && data.error && String(data.error).toLowerCase().includes("unauthorized"))) {
      throw new Error("Unauthorized — please sign in again.");
    }
    return data;
  }

  window.cmsApi = {
    getToken: getToken,
    getUser: getUser,
    setSession: setSession,
    clearSession: clearSession,
    fetch: apiFetch,
  };
})();
