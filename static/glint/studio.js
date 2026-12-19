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

  function drawTrafficChart() {
    var canvas = document.querySelector("[data-traffic-chart]");
    var dataElement = document.getElementById("traffic-chart-data");
    if (!canvas || !dataElement) return;
    var data = JSON.parse(dataElement.textContent || "[]");
    var rect = canvas.getBoundingClientRect();
    if (!rect.width) return;
    var height = 280;
    var dpr = window.devicePixelRatio || 1;
    canvas.width = rect.width * dpr;
    canvas.height = height * dpr;
    canvas.style.height = height + "px";
    var ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, rect.width, height);

    var styles = getComputedStyle(document.documentElement);
    var text = styles.getPropertyValue("--text-muted").trim();
    var grid = styles.getPropertyValue("--bg-soft").trim();
    var accent = styles.getPropertyValue("--accent").trim();
    var success = styles.getPropertyValue("--success").trim();
    var max = Math.max(1, ...data.map(function (row) {
      return Math.max(row.impressions, row.clicks);
    }));
    var pad = { left: 42, right: 12, top: 18, bottom: 34 };
    var chartWidth = rect.width - pad.left - pad.right;
    var chartHeight = height - pad.top - pad.bottom;

    ctx.font = "10px Satoshi, sans-serif";
    ctx.textAlign = "right";
    ctx.fillStyle = text;
    ctx.strokeStyle = grid;
    ctx.lineWidth = 1;
    for (var i = 0; i <= 4; i++) {
      var y = pad.top + (chartHeight * i / 4);
      ctx.beginPath();
      ctx.moveTo(pad.left, y);
      ctx.lineTo(rect.width - pad.right, y);
      ctx.stroke();
      ctx.fillText(String(Math.round(max * (4 - i) / 4)), pad.left - 8, y + 3);
    }

    function drawLine(field, color) {
      if (!data.length) return;
      ctx.beginPath();
      ctx.strokeStyle = color;
      ctx.lineWidth = 2;
      data.forEach(function (row, index) {
        var x = pad.left + (data.length === 1 ? chartWidth / 2 : chartWidth * index / (data.length - 1));
        var y = pad.top + chartHeight - (row[field] / max * chartHeight);
        if (index === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      });
      ctx.stroke();
    }
    drawLine("impressions", accent);
    drawLine("clicks", success);

    ctx.textAlign = "center";
    ctx.fillStyle = text;
    var labelCount = Math.min(data.length, 6);
    for (var j = 0; j < labelCount; j++) {
      var index = data.length === 1 ? 0 : Math.round(j * (data.length - 1) / (labelCount - 1));
      var x = pad.left + (data.length === 1 ? chartWidth / 2 : chartWidth * index / (data.length - 1));
      var label = data[index].date.slice(5);
      ctx.fillText(label, x, height - 10);
    }

    if (!data.some(function (row) { return row.impressions || row.clicks; })) {
      ctx.textAlign = "center";
      ctx.fillStyle = text;
      ctx.fillText("No activity in this range", rect.width / 2, pad.top + chartHeight / 2);
    }
  }
  drawTrafficChart();
  window.addEventListener("resize", drawTrafficChart);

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
