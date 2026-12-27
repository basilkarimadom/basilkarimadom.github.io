/* ==========================================================================
   Minimalist site interactions — zero external dependencies
   ========================================================================== */
(function () {
  "use strict";

  // 1. Sticky navbar scroll state
  var nav = document.getElementById("mainNav");
  if (nav) {
    var onScroll = function () {
      if (window.scrollY > 40) {
        nav.classList.add("is-scrolled");
      } else {
        nav.classList.remove("is-scrolled");
      }
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  }

  // 2. Mobile menu drawer
  var toggle = document.getElementById("navToggle");
  var menu = document.getElementById("navMenu");
  if (toggle && menu) {
    toggle.addEventListener("click", function () {
      var open = menu.classList.toggle("is-open");
      toggle.setAttribute("aria-expanded", String(open));
      var icon = toggle.querySelector("i");
      if (icon) {
        icon.className = open ? "bi bi-x-lg" : "bi bi-list";
      }
    });

    menu.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", function () {
        menu.classList.remove("is-open");
        toggle.setAttribute("aria-expanded", "false");
        var icon = toggle.querySelector("i");
        if (icon) icon.className = "bi bi-list";
      });
    });
  }

  // 3. Toast helper + Copy-to-clipboard buttons
  var toast = document.getElementById("siteToast");
  var toastTimer = null;
  function showToast(msg) {
    if (!toast) return;
    toast.textContent = msg;
    toast.classList.add("is-visible");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      toast.classList.remove("is-visible");
    }, 2200);
  }

  document.querySelectorAll("[data-copy]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var value = btn.getAttribute("data-copy");
      var label = btn.getAttribute("data-copy-label") || "Copied to clipboard";
      if (!value) return;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(value).then(function () {
          showToast(label);
        }).catch(function () {
          showToast(value);
        });
      } else {
        var ta = document.createElement("textarea");
        ta.value = value;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        try {
          document.execCommand("copy");
          showToast(label);
        } catch (e) {
          showToast(value);
        }
        document.body.removeChild(ta);
      }
    });
  });

  // 3b. Anti-scraping email reconstruction (no raw email/mailto in HTML source)
  function buildAddr(el) {
    var u = el.getAttribute("data-eu") || "";
    var d = el.getAttribute("data-ed") || "";
    var t = el.getAttribute("data-et") || "";
    return u && d && t ? u + "@" + d + "." + t : "";
  }

  document.querySelectorAll("[data-email-copy]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var addr = buildAddr(btn);
      var label = btn.getAttribute("data-copy-label") || "Email copied";
      if (!addr) return;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(addr).then(function () {
          showToast(label);
        }).catch(function () {
          showToast(addr);
        });
      } else {
        showToast(addr);
      }
    });
  });

  document.querySelectorAll("[data-email-open]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var addr = buildAddr(btn);
      if (addr) {
        window.location.href = "mai" + "lto:" + addr;
      }
    });
  });

  // 4. Publications live filter (year chips + search)
  var pubItems = document.querySelectorAll("[data-pub-item]");
  var filterChips = document.querySelectorAll("[data-pub-year-filter]");
  var searchInput = document.getElementById("pubSearch");
  var countEl = document.getElementById("pubVisibleCount");

  if (pubItems.length > 0 && (filterChips.length > 0 || searchInput)) {
    var activeYear = "all";
    var query = "";

    var applyFilter = function () {
      var visible = 0;
      pubItems.forEach(function (item) {
        var year = item.getAttribute("data-year") || "";
        var hay = (item.getAttribute("data-search") || "").toLowerCase();
        var matchYear = activeYear === "all" || year === activeYear;
        var matchQuery = !query || hay.indexOf(query) !== -1;
        if (matchYear && matchQuery) {
          item.classList.remove("is-hidden");
          visible++;
        } else {
          item.classList.add("is-hidden");
        }
      });
      if (countEl) {
        countEl.textContent = "Showing " + visible + " of " + pubItems.length + " peer-reviewed articles";
      }
    };

    filterChips.forEach(function (chip) {
      chip.addEventListener("click", function () {
        filterChips.forEach(function (c) { c.classList.remove("is-active"); });
        chip.classList.add("is-active");
        activeYear = chip.getAttribute("data-pub-year-filter");
        applyFilter();
      });
    });

    if (searchInput) {
      searchInput.addEventListener("input", function () {
        query = searchInput.value.trim().toLowerCase();
        applyFilter();
      });
    }

    applyFilter();
  }

  // 5. Lightbox modal for gallery & graphical abstracts
  var lightbox = document.getElementById("siteLightbox");
  var lightboxImg = document.getElementById("lightboxImg");
  var lightboxCaption = document.getElementById("lightboxCaption");
  var lightboxClose = document.getElementById("lightboxClose");

  if (lightbox && lightboxImg) {
    var closeLightbox = function () {
      lightbox.classList.remove("is-open");
      lightbox.setAttribute("aria-hidden", "true");
    };

    document.querySelectorAll("[data-lightbox]").forEach(function (trigger) {
      trigger.addEventListener("click", function (e) {
        e.preventDefault();
        var src = trigger.getAttribute("data-lightbox") || trigger.getAttribute("href");
        var caption = trigger.getAttribute("data-caption") || "";
        lightboxImg.src = src;
        lightboxImg.alt = caption;
        if (lightboxCaption) lightboxCaption.textContent = caption;
        lightbox.classList.add("is-open");
        lightbox.setAttribute("aria-hidden", "false");
      });
    });

    if (lightboxClose) lightboxClose.addEventListener("click", closeLightbox);
    lightbox.addEventListener("click", function (e) {
      if (e.target === lightbox) closeLightbox();
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") closeLightbox();
    });
  }
})();
