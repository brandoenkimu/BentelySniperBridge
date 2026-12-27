/* Risk calculator: shows whether the broker's minimum lot breaks your risk rule. */
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var bal = $("c-bal"), risk = $("c-risk"), stop = $("c-stop"), type = $("c-type"), pipv = $("c-pipv"), minlot = $("c-min");
  if (!bal) return;
  var presets = { standard: 10, cent: 0.1 };

  function money(n) { return isFinite(n) ? n.toFixed(2) : "-"; }

  function calc() {
    var b = +bal.value, r = +risk.value, s = +stop.value, pv = +pipv.value, min = +minlot.value;
    var riskAmt = b * r / 100, lossPerLot = s * pv;
    var ideal = lossPerLot > 0 ? riskAmt / lossPerLot : NaN;
    var lots = Math.floor(ideal / 0.01 + 1e-9) * 0.01;
    var fits = isFinite(lots) && lots >= min - 1e-12;
    var used = fits ? lots : min;
    var realLoss = used * lossPerLot, realPct = b > 0 ? realLoss / b * 100 : NaN;

    $("o-amt").textContent = money(riskAmt);
    $("o-ideal").textContent = isFinite(ideal) ? ideal.toFixed(4) : "-";
    $("o-lots").textContent = isFinite(used) ? used.toFixed(2) : "-";
    $("o-loss").textContent = money(realLoss);
    $("o-pct").textContent = isFinite(realPct) ? realPct.toFixed(1) + "%" : "-";

    var v = $("o-verdict");
    if (!isFinite(realPct)) { v.className = "verdict"; v.textContent = "Enter valid numbers."; return; }
    if (!fits) {
      v.className = "verdict bad";
      v.textContent = "The smallest lot your broker allows risks " + realPct.toFixed(1) + "% of your balance, above your " + r + "% rule. " +
        "The bot would skip this trade. Consider a cent account, a smaller stop, or a larger balance.";
    } else if (realPct > r * 1.05) {
      v.className = "verdict bad";
      v.textContent = "Rounding pushes real risk to " + realPct.toFixed(1) + "%.";
    } else {
      v.className = "verdict ok";
      v.textContent = "This fits your rule. Real risk is about " + realPct.toFixed(1) + "% of your balance. Spread and slippage are extra.";
    }
  }

  type.addEventListener("change", function () { pipv.value = presets[type.value]; calc(); });
  [bal, risk, stop, pipv, minlot].forEach(function (el) { el.addEventListener("input", calc); });
  calc();
})();
