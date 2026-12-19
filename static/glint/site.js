(function () {
  function setTheme(theme) {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("glint-theme", theme);
    } catch (error) {}
    var community = document.body.classList.contains("community-app");
    var themeColor = community
      ? theme === "dark" ? "#171719" : "#F7F6F2"
      : theme === "dark" ? "#101319" : "#f4f6f8";
    document.querySelector('meta[name="theme-color"]')?.setAttribute(
      "content",
      themeColor
    );
  }

  document.querySelectorAll("[data-theme-toggle]").forEach(function (button) {
    button.addEventListener("click", function () {
      setTheme(
        document.documentElement.dataset.theme === "dark" ? "light" : "dark"
      );
    });
  });

  document.querySelectorAll("[data-auth-provider]").forEach(function (link) {
    link.addEventListener("click", function (event) {
      if (link.getAttribute("aria-disabled") === "true") {
        event.preventDefault();
        return;
      }
      link.setAttribute("aria-disabled", "true");
      link.setAttribute("aria-busy", "true");
      link.classList.add("is-loading");
      var status = link.querySelector("[data-auth-provider-status]");
      if (status) status.textContent = "Connecting to GitHub.";
    });
  });

  var header = document.querySelector("[data-header]");
  var toggle = document.querySelector(".nav-toggle");
  var navigation = document.querySelector(".primary-nav");
  var backdrop = document.querySelector("[data-nav-backdrop]");

  function setNavigationOpen(open) {
    if (!toggle || !navigation) return;
    toggle.setAttribute("aria-expanded", String(open));
    toggle.setAttribute("aria-label", open ? "Close navigation" : "Open navigation");
    toggle.setAttribute("title", open ? "Close navigation" : "Open navigation");
    navigation.classList.toggle("is-open", open);
    document.body.classList.toggle("nav-open", open);
  }

  function updateHeader() {
    if (header) header.classList.toggle("is-scrolled", window.scrollY > 20);
  }
  updateHeader();
  window.addEventListener("scroll", updateHeader, { passive: true });

  if (toggle && navigation) {
    toggle.addEventListener("click", function () {
      setNavigationOpen(toggle.getAttribute("aria-expanded") !== "true");
    });
    navigation.addEventListener("click", function (event) {
      var closeButton = event.target.closest("[data-nav-close]");
      if (closeButton) {
        setNavigationOpen(false);
        toggle.focus();
        return;
      }
      if (event.target.closest("a")) setNavigationOpen(false);
    });
  }
  if (backdrop) backdrop.addEventListener("click", function () { setNavigationOpen(false); });
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && document.body.classList.contains("nav-open")) {
      setNavigationOpen(false);
      if (toggle) toggle.focus();
    }
  });

  if (
    !("IntersectionObserver" in window) ||
    window.matchMedia("(prefers-reduced-motion: reduce)").matches ||
    window.matchMedia("(max-width: 900px)").matches
  ) return;

  document.querySelectorAll("[data-scrolly]").forEach(function (scrolly) {
    var steps = scrolly.querySelectorAll(".story-step");
    var visual = scrolly.querySelector(".sticky-product");
    if (!steps.length) return;

    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        var index = Number(entry.target.getAttribute("data-step") || 0);
        steps.forEach(function (step, stepIndex) {
          step.classList.toggle("is-active", stepIndex === index);
        });
        if (visual) visual.dataset.activeStep = String(index);
      });
    }, { rootMargin: "-38% 0px -38% 0px", threshold: 0 });

    steps.forEach(function (step) { observer.observe(step); });
  });
})();
