/* Polls the payment status until M-Pesa confirms, fails or is cancelled. */
(function () {
  "use strict";
  var box = document.getElementById("pay");
  if (!box) return;
  var icon = document.getElementById("payIcon"), title = document.getElementById("payTitle"), msg = document.getElementById("payMsg"),
      detail = document.getElementById("payDetail"), spinner = document.getElementById("paySpinner"), actions = document.getElementById("payActions");

  function finish(d) {
    spinner.style.display = "none";
    if (d.status === "success") {
      icon.className = "pay-icon ok"; icon.innerHTML = '<i class="bi bi-check2-circle"></i>';
      title.textContent = "Payment received"; msg.textContent = d.message + (d.receipt ? " Receipt " + d.receipt + "." : "");
      actions.innerHTML = '<a class="btn btn-gold" href="/dashboard/">Go to dashboard</a>';
    } else {
      icon.className = "pay-icon bad"; icon.innerHTML = '<i class="bi bi-x-circle"></i>';
      title.textContent = d.status === "cancelled" ? "Payment cancelled" : "Payment did not go through";
      msg.textContent = d.message; detail.textContent = d.detail || "";
      actions.innerHTML = '<a class="btn btn-gold" href="/pricing/">Try again</a>';
    }
  }
  function poll() {
    fetch(box.dataset.status, { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (d) { if (d.status === "pending") { setTimeout(poll, 3000); } else { finish(d); } })
      .catch(function () { setTimeout(poll, 5000); });
  }
  poll();
})();
