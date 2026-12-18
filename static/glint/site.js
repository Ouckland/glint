(function () {
  function setTheme(theme) {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("glint-theme", theme);
    } catch (error) {}
    document.querySelector('meta[name="theme-color"]')?.setAttribute(
      "content",
      theme === "dark" ? "#101319" : "#f4f6f8"
    );
  }

  document.querySelectorAll("[data-theme-toggle]").forEach(function (button) {
    button.addEventListener("click", function () {
      setTheme(
        document.documentElement.dataset.theme === "dark" ? "light" : "dark"
      );
    });
  });

  var header = document.querySelector("[data-header]");
  var toggle = document.querySelector(".nav-toggle");
  var navigation = document.querySelector(".primary-nav");

  function updateHeader() {
    if (header) header.classList.toggle("is-scrolled", window.scrollY > 20);
  }
  updateHeader();
  window.addEventListener("scroll", updateHeader, { passive: true });

  if (toggle && navigation) {
    toggle.addEventListener("click", function () {
      var open = toggle.getAttribute("aria-expanded") === "true";
      toggle.setAttribute("aria-expanded", String(!open));
      navigation.classList.toggle("is-open", !open);
      document.body.classList.toggle("nav-open", !open);
    });
    navigation.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", function () {
        toggle.setAttribute("aria-expanded", "false");
        navigation.classList.remove("is-open");
        document.body.classList.remove("nav-open");
      });
    });
  }

  if (!("IntersectionObserver" in window) || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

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
