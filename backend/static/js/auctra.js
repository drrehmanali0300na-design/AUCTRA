// AUCTRA main interactions: nav, countdowns, card tilt, watchlist, live bids.
(function () {
  "use strict";
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  var toggle = document.querySelector(".nav-toggle");
  var links = document.querySelector(".nav-links");
  if (toggle && links) {
    toggle.addEventListener("click", function () {
      var open = links.classList.toggle("open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  function pad(n) { return String(n).padStart(2, "0"); }
  function tickCountdowns() {
    var now = Date.now();
    document.querySelectorAll("[data-countdown]").forEach(function (el) {
      var end = new Date(el.getAttribute("data-countdown")).getTime();
      var diff = end - now;
      if (isNaN(end)) return;
      if (diff <= 0) { el.textContent = "Ended"; return; }
      var d = Math.floor(diff / 86400000);
      var h = Math.floor(diff % 86400000 / 3600000);
      var m = Math.floor(diff % 3600000 / 60000);
      var s = Math.floor(diff % 60000 / 1000);
      el.textContent = (d > 0 ? d + "d " : "") + pad(h) + ":" + pad(m) + ":" + pad(s);
    });
  }
  tickCountdowns();
  setInterval(tickCountdowns, 1000);

  // Subtle 3D tilt on auction cards
  if (!reduced && window.matchMedia("(pointer: fine)").matches) {
    document.querySelectorAll(".auction-card").forEach(function (card) {
      card.addEventListener("mousemove", function (e) {
        var r = card.getBoundingClientRect();
        var x = (e.clientX - r.left) / r.width - 0.5;
        var y = (e.clientY - r.top) / r.height - 0.5;
        card.style.transform = "perspective(900px) rotateY(" + (x * 7) + "deg) rotateX(" + (-y * 7) + "deg) translateY(-4px)";
      });
      card.addEventListener("mouseleave", function () { card.style.transform = ""; });
    });
  }

  // Animated counters, started when they scroll into view
  function runCounter(el) {
    var target = parseFloat(el.getAttribute("data-counter")) || 0;
    if (reduced) { el.textContent = Math.round(target).toLocaleString("en-PK"); return; }
    var start = null;
    function step(ts) {
      if (!start) start = ts;
      var p = Math.min((ts - start) / 1400, 1);
      var eased = 1 - Math.pow(1 - p, 3);
      el.textContent = Math.round(target * eased).toLocaleString("en-PK");
      if (p < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }
  if ("IntersectionObserver" in window) {
    var counterIO = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) { runCounter(entry.target); counterIO.unobserve(entry.target); }
      });
    }, { threshold: 0.4 });
    document.querySelectorAll("[data-counter]").forEach(function (el) { counterIO.observe(el); });
  } else {
    document.querySelectorAll("[data-counter]").forEach(runCounter);
  }

  // Gallery thumbnails
  var mainImg = document.getElementById("gallery-main-img");
  document.querySelectorAll(".thumbs button").forEach(function (btn) {
    btn.addEventListener("click", function () {
      if (mainImg) mainImg.src = btn.getAttribute("data-src");
      document.querySelectorAll(".thumbs button").forEach(function (b) { b.classList.remove("active"); });
      btn.classList.add("active");
    });
  });

  // Live bidding via WebSocket (progressive enhancement; POST still works)
  var bidPanel = document.querySelector("[data-listing-id]");
  if (bidPanel && "WebSocket" in window) {
    var listingId = bidPanel.getAttribute("data-listing-id");
    var proto = window.location.protocol === "https:" ? "wss" : "ws";
    try {
      var socket = new WebSocket(proto + "://" + window.location.host + "/ws/auctions/" + listingId + "/");
      socket.onmessage = function (event) {
        var data;
        try { data = JSON.parse(event.data); } catch (e) { return; }
        if (data.event === "bid") {
          var price = document.getElementById("current-price");
          var count = document.getElementById("bid-count");
          var minBid = document.getElementById("min-bid");
          var amountInput = document.getElementById("bid-amount");
          var liveNote = document.getElementById("live-note");
          if (price) price.textContent = "Rs " + Math.round(Number(data.current_price)).toLocaleString("en-PK");
          if (count) count.textContent = data.bid_count;
          if (minBid) minBid.textContent = "Rs " + Math.round(Number(data.minimum_next_bid)).toLocaleString("en-PK");
          if (amountInput) { amountInput.min = data.minimum_next_bid; amountInput.value = data.minimum_next_bid; }
          if (liveNote) liveNote.textContent = "Live: " + data.bidder + " just bid Rs " + Math.round(Number(data.current_price)).toLocaleString("en-PK") + ".";
          var history = document.getElementById("bid-history-body");
          if (history) {
            var row = document.createElement("tr");
            row.innerHTML = "<td></td><td></td><td>Just now</td>";
            row.children[0].textContent = data.bidder;
            row.children[1].textContent = "Rs " + Math.round(Number(data.current_price)).toLocaleString("en-PK");
            history.prepend(row);
          }
        } else if (data.event === "closed") {
          window.location.reload();
        }
      };
    } catch (e) { /* bidding still works through the form */ }
  }

  // Sticky nav shrinks and deepens its blur once you scroll
  var header = document.querySelector(".site-header");
  if (header) {
    var onScrollNav = function () {
      header.classList.toggle("scrolled", window.scrollY > 40);
    };
    onScrollNav();
    window.addEventListener("scroll", onScrollNav, { passive: true });
  }

  // Scroll-driven 3D reveals (GSAP ScrollTrigger when available).
  // Progressive enhancement: content is visible by default in CSS;
  // we only animate FROM an offset once GSAP is confirmed loaded.
  if (!reduced && window.gsap && window.ScrollTrigger) {
    gsap.registerPlugin(ScrollTrigger);
    var revealGroups = [
      ".auction-card", ".category-card", ".step-card",
      ".testimonial", ".stat-card", ".section-head", ".form-card"
    ];
    revealGroups.forEach(function (selector) {
      var items = gsap.utils.toArray(selector);
      if (!items.length) return;
      // Group items by their section so each row cascades together
      var byParent = new Map();
      items.forEach(function (el) {
        var key = el.closest("section, .dash, main") || document.body;
        if (!byParent.has(key)) byParent.set(key, []);
        byParent.get(key).push(el);
      });
      byParent.forEach(function (group) {
        gsap.from(group, {
          y: 56, z: -140, rotationX: 14, opacity: 0,
          transformPerspective: 1100, transformOrigin: "50% 100%",
          duration: 0.95, ease: "power3.out", stagger: 0.09,
          clearProps: "transform,opacity",
          scrollTrigger: { trigger: group[0], start: "top 88%", once: true }
        });
      });
    });
    // Hero copy drifts up and fades slightly as you scroll past it
    if (document.querySelector(".hero")) {
      gsap.to(".hero-grid > div:first-child", {
        y: -46, opacity: 0.25, ease: "none",
        scrollTrigger: { trigger: ".hero", start: "top top", end: "bottom top", scrub: true }
      });
      gsap.to(".hero-3d", {
        y: 70, rotationY: -7, rotationX: 4, ease: "none",
        transformPerspective: 1400,
        scrollTrigger: { trigger: ".hero", start: "top top", end: "bottom top", scrub: true }
      });
    }
    // Section headings slide in with a slight 3D tilt
    gsap.utils.toArray(".section h2").forEach(function (h) {
      gsap.from(h, {
        x: -34, rotationY: 12, opacity: 0, duration: 0.8, ease: "power3.out",
        transformPerspective: 900, clearProps: "transform,opacity",
        scrollTrigger: { trigger: h, start: "top 90%", once: true }
      });
    });
  }
})();
