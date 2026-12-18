(function () {
  function setTheme(theme) {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("glint-theme", theme);
    } catch (error) {}
  }

  document.querySelectorAll("[data-theme-toggle]").forEach(function (button) {
    button.addEventListener("click", function () {
      setTheme(
        document.documentElement.dataset.theme === "dark" ? "light" : "dark"
      );
    });
  });

  var sidebar = document.querySelector("[data-studio-sidebar]");
  var sidebarToggle = document.querySelector("[data-sidebar-toggle]");
  var mobileToggle = document.querySelector("[data-mobile-nav-toggle]");
  var backdrop = document.querySelector("[data-sidebar-backdrop]");
  var mobileQuery = window.matchMedia("(max-width: 900px)");

  function isCollapsed() {
    return document.documentElement.dataset.studioSidebarCollapsed === "true";
  }

  function setCollapsed(collapsed) {
    document.documentElement.dataset.studioSidebarCollapsed = String(collapsed);
    try {
      localStorage.setItem("glint-studio-sidebar-collapsed", String(collapsed));
    } catch (error) {}
    if (sidebarToggle) {
      sidebarToggle.setAttribute(
        "aria-label",
        collapsed ? "Expand sidebar" : "Collapse sidebar"
      );
      sidebarToggle.setAttribute(
        "title",
        collapsed ? "Expand sidebar" : "Collapse sidebar"
      );
    }
  }

  function setMobileOpen(open) {
    document.body.classList.toggle("studio-mobile-nav-open", open);
    if (mobileToggle) {
      mobileToggle.setAttribute("aria-expanded", String(open));
      mobileToggle.setAttribute(
        "aria-label",
        open ? "Close navigation" : "Open navigation"
      );
    }
    if (sidebarToggle) {
      var label = mobileQuery.matches
        ? (open ? "Close navigation" : "Open navigation")
        : (isCollapsed() ? "Expand sidebar" : "Collapse sidebar");
      sidebarToggle.setAttribute("aria-label", label);
      sidebarToggle.setAttribute("title", label);
    }
    if (sidebar) sidebar.inert = mobileQuery.matches && !open;
  }

  try {
    setCollapsed(localStorage.getItem("glint-studio-sidebar-collapsed") === "true");
  } catch (error) {
    setCollapsed(false);
  }
  setMobileOpen(false);

  if (sidebarToggle) {
    sidebarToggle.addEventListener("click", function () {
      if (mobileQuery.matches) {
        setMobileOpen(false);
      } else {
        setCollapsed(!isCollapsed());
      }
    });
  }

  if (mobileToggle) {
    mobileToggle.addEventListener("click", function () {
      setMobileOpen(!document.body.classList.contains("studio-mobile-nav-open"));
    });
  }

  if (backdrop) backdrop.addEventListener("click", function () { setMobileOpen(false); });

  if (sidebar) {
    sidebar.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", function () {
        if (mobileQuery.matches) setMobileOpen(false);
      });
    });
  }

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && document.body.classList.contains("studio-mobile-nav-open")) {
      setMobileOpen(false);
      if (mobileToggle) mobileToggle.focus();
    }
  });

  function handleViewportChange() {
    if (!mobileQuery.matches) setMobileOpen(false);
    if (sidebar) sidebar.inert = mobileQuery.matches && !document.body.classList.contains("studio-mobile-nav-open");
  }
  if (mobileQuery.addEventListener) {
    mobileQuery.addEventListener("change", handleViewportChange);
  } else {
    mobileQuery.addListener(handleViewportChange);
  }

  document.addEventListener("click", function (event) {
    var button = event.target.closest("[data-copy]");
    if (!button) return;
    var target = document.getElementById(button.getAttribute("data-copy"));
    var status = document.querySelector(".studio-copy-status");
    if (!target) return;
    var text = target.textContent;

    function success() {
      if (status) status.textContent = "Copied to clipboard.";
      button.textContent = "Copied";
      window.setTimeout(function () {
        button.textContent = "Copy snippet";
      }, 1800);
    }

    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(success).catch(function () {});
    } else {
      var textarea = document.createElement("textarea");
      textarea.value = text;
      textarea.setAttribute("readonly", "");
      textarea.style.position = "fixed";
      textarea.style.opacity = "0";
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand("copy");
      textarea.remove();
      success();
    }
  });
})();
