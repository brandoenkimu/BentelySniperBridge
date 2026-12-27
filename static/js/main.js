/* BentelySniperBridge front-end behaviour. Plain JS, no build step. */
(function () {
  "use strict";
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var $ = function (s, c) { return (c || document).querySelector(s); };
  var $$ = function (s, c) { return Array.prototype.slice.call((c || document).querySelectorAll(s)); };

  /* Top bar state + hero parallax */
  var nav = $("#siteNav"), heroBg = $(".hero-bg");
  function onScroll() {
    if (nav) nav.classList.toggle("scrolled", window.scrollY > 20);
    if (heroBg && !reduce) heroBg.style.transform = "translate3d(0," + (window.scrollY * 0.22) + "px,0) scale(1.08)";
  }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  /* Animated counters */
  function count(el) {
    var to = parseFloat(el.dataset.count), d = parseInt(el.dataset.decimals || "0", 10), s = el.dataset.suffix || "", t0 = null;
    if (reduce) { el.textContent = to.toFixed(d) + s; return; }
    el.textContent = (0).toFixed(d) + s;  // start from zero, then count up
    (function step(t) {
      t0 = t0 || t;
      var p = Math.min((t - t0) / 1400, 1), e = 1 - Math.pow(1 - p, 3);
      el.textContent = (to * e).toFixed(d) + s;
      if (p < 1) requestAnimationFrame(step);
    })(performance.now());
  }

  /* Reveal on scroll (also starts counters and the timeline line) */
  var items = $$(".reveal");
  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) return;
        en.target.classList.add("visible");
        $$("[data-count]", en.target).forEach(count);
        io.unobserve(en.target);
      });
    }, { threshold: 0.15 });
    items.forEach(function (el) { io.observe(el); });
  } else {
    items.forEach(function (el) { el.classList.add("visible"); $$("[data-count]", el).forEach(count); });
  }

  /* Cursor spotlight on cards */
  $$(".spot").forEach(function (card) {
    card.addEventListener("pointermove", function (e) {
      var r = card.getBoundingClientRect();
      card.style.setProperty("--mx", (e.clientX - r.left) + "px");
      card.style.setProperty("--my", (e.clientY - r.top) + "px");
    });
  });

  /* 3D tilt */
  var tilt = $(".tilt");
  if (tilt && !reduce) {
    tilt.addEventListener("mousemove", function (e) {
      var r = tilt.getBoundingClientRect(), x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5;
      tilt.style.animation = "none";
      tilt.style.transform = "perspective(900px) rotateX(" + (-y * 8).toFixed(2) + "deg) rotateY(" + (x * 8).toFixed(2) + "deg)";
    });
    tilt.addEventListener("mouseleave", function () { tilt.style.transform = ""; tilt.style.animation = ""; });
  }

  /* Principle carousel */
  var slides = $$(".q"), dots = $$(".dots span"), idx = 0, timer;
  function show(i) {
    idx = (i + slides.length) % slides.length;
    slides.forEach(function (s, n) { s.classList.toggle("active", n === idx); });
    dots.forEach(function (d, n) { d.classList.toggle("on", n === idx); });
  }
  if (slides.length) {
    var start = function () { if (!reduce) timer = setInterval(function () { show(idx + 1); }, 4200); };
    dots.forEach(function (d, n) { d.addEventListener("click", function () { clearInterval(timer); show(n); start(); }); });
    start();
  }

  /* Scroll spy: highlights nav, rail and bottom-bar items on the landing page */
  var ids = ["top", "toolkit", "journey", "roles", "telegram", "risk"], secs = ids.map(function (i) { return document.getElementById(i); }).filter(Boolean);
  if (secs.length && "IntersectionObserver" in window) {
    var spy = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) return;
        $$("[data-spy]").forEach(function (a) { a.classList.toggle("active", a.dataset.spy === en.target.id); });
      });
    }, { rootMargin: "-45% 0px -50% 0px" });
    secs.forEach(function (s) { spy.observe(s); });
  }

  /* Close the More drawer after choosing a link */
  $$(".more-list a").forEach(function (a) {
    a.addEventListener("click", function () {
      var el = $("#moreMenu");
      if (el && window.bootstrap) bootstrap.Offcanvas.getOrCreateInstance(el).hide();
    });
  });

  /* Candlestick background */
  var canvas = $("#market-canvas");
  if (canvas && canvas.getContext && !reduce) {
    var ctx = canvas.getContext("2d"), dpr = window.devicePixelRatio || 1, candles = [], gap = 26, off = 0, price = 100;
    var make = function () {
      var o = price, c = o + (Math.random() - 0.5) * 4;
      price = c;
      return { o: o, c: c, h: Math.max(o, c) + Math.random() * 1.5, l: Math.min(o, c) - Math.random() * 1.5 };
    };
    var resize = function () {
      canvas.width = canvas.offsetWidth * dpr; canvas.height = canvas.offsetHeight * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      candles = []; price = 100;
      for (var i = 0, n = Math.ceil(canvas.offsetWidth / gap) + 4; i < n; i++) candles.push(make());
    };
    var draw = function () {
      var w = canvas.offsetWidth, h = canvas.offsetHeight, min = Infinity, max = -Infinity;
      ctx.clearRect(0, 0, w, h);
      candles.forEach(function (c) { min = Math.min(min, c.l); max = Math.max(max, c.h); });
      var k = (h * 0.55) / Math.max(max - min, 1), y = function (p) { return h * 0.5 - (p - (min + max) / 2) * k; };
      candles.forEach(function (c, i) {
        var x = i * gap - off, col = c.c >= c.o ? "rgba(242,194,48,.85)" : "rgba(170,180,200,.45)";
        ctx.strokeStyle = ctx.fillStyle = col;
        ctx.beginPath(); ctx.moveTo(x + 6, y(c.h)); ctx.lineTo(x + 6, y(c.l)); ctx.stroke();
        var t = y(Math.max(c.o, c.c)), b = y(Math.min(c.o, c.c));
        ctx.fillRect(x + 2, t, 8, Math.max(b - t, 2));
      });
      off += 0.35;
      if (off >= gap) { off -= gap; candles.shift(); candles.push(make()); }
      requestAnimationFrame(draw);
    };
    resize(); window.addEventListener("resize", resize); requestAnimationFrame(draw);
  }

  /* Auto-dismiss success messages */
  $$(".alert.alert-success").forEach(function (el) {
    setTimeout(function () { if (window.bootstrap) bootstrap.Alert.getOrCreateInstance(el).close(); }, 6000);
  });

  /* Copy buttons for code blocks */
  $$("[data-copy-target]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var target = document.getElementById(btn.dataset.copyTarget);
      if (!target || !navigator.clipboard) return;
      navigator.clipboard.writeText(target.textContent).then(function () {
        var old = btn.innerHTML; btn.innerHTML = '<i class="bi bi-check2"></i> Copied';
        setTimeout(function () { btn.innerHTML = old; }, 1600);
      });
    });
  });
})();
