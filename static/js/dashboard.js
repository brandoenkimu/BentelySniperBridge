/* Dashboard charts (Chart.js, self-hosted). Data comes from the json_script block. */
(function () {
  "use strict";
  var el = document.getElementById("chart-data");
  if (!el || !window.Chart) return;
  var d = JSON.parse(el.textContent);
  var gold = "#f2c230", green = "#3ddc97", red = "#ff6b6b", grey = "#566178";
  Chart.defaults.color = "#8b97b0";
  Chart.defaults.font.family = "Inter, system-ui, sans-serif";
  Chart.defaults.borderColor = "rgba(255,255,255,.07)";
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var base = { responsive: true, maintainAspectRatio: false, animation: reduce ? false : { duration: 900 } };

  var eq = document.getElementById("equityChart");
  if (eq && d.equity.values.length) {
    var ctx = eq.getContext("2d"), g = ctx.createLinearGradient(0, 0, 0, 270);
    g.addColorStop(0, "rgba(242,194,48,.35)"); g.addColorStop(1, "rgba(242,194,48,0)");
    new Chart(eq, {
      type: "line",
      data: { labels: d.equity.labels, datasets: [{ label: d.account || "Equity", data: d.equity.values, borderColor: gold, backgroundColor: g, fill: true, tension: .3, pointRadius: 0, borderWidth: 2 }] },
      options: Object.assign({}, base, { plugins: { legend: { display: false } }, interaction: { intersect: false, mode: "index" },
        scales: { x: { ticks: { maxTicksLimit: 6 }, grid: { display: false } }, y: { ticks: { maxTicksLimit: 5 } } } })
    });
  }

  var daily = document.getElementById("dailyChart");
  if (daily) {
    new Chart(daily, {
      type: "bar",
      data: { labels: d.daily.labels, datasets: [
        { label: "Buy", data: d.daily.buy, backgroundColor: green, borderRadius: 3 },
        { label: "Sell", data: d.daily.sell, backgroundColor: red, borderRadius: 3 },
        { label: "Hold", data: d.daily.hold, backgroundColor: grey, borderRadius: 3 }] },
      options: Object.assign({}, base, { plugins: { legend: { position: "bottom", labels: { boxWidth: 10 } } },
        scales: { x: { stacked: true, grid: { display: false }, ticks: { maxTicksLimit: 7 } }, y: { stacked: true, ticks: { precision: 0, maxTicksLimit: 5 } } } })
    });
  }

  var mix = document.getElementById("mixChart");
  if (mix) {
    new Chart(mix, {
      type: "doughnut",
      data: { labels: ["Buy", "Sell", "Hold"], datasets: [{ data: [d.mix.buy, d.mix.sell, d.mix.hold], backgroundColor: [green, red, grey], borderWidth: 0 }] },
      options: Object.assign({}, base, { cutout: "68%", plugins: { legend: { position: "bottom", labels: { boxWidth: 10 } } } })
    });
  }
})();
