/* Sign in with Google (Google Identity Services). Sends the credential to our server, which verifies it. */
(function () {
  "use strict";
  function cookie(name) {
    var m = document.cookie.match("(^|;)\\s*" + name + "=([^;]+)");
    return m ? decodeURIComponent(m.pop()) : "";
  }
  window.bsbGoogle = function (response) {
    var box = document.getElementById("g_id_onload"), err = document.getElementById("googleError");
    if (err) err.textContent = "";
    fetch(box.dataset.endpoint, {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": cookie("csrftoken") },
      body: JSON.stringify({ credential: response.credential, mode: window.BSB_GOOGLE_MODE || "login" })
    }).then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); })
      .then(function (x) {
        if (x.ok && x.d.ok) { window.location.href = x.d.redirect; }
        else if (err) { err.textContent = x.d.error || "Google sign-in failed."; }
      })
      .catch(function () { if (err) err.textContent = "Could not reach the server."; });
  };
})();
