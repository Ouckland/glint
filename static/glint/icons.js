(function () {
  var paths = {
    "arrow-right": '<path d="M7 16 16 8M8 8h8v8"/>',
    "app-window": '<rect x="5" y="7" width="22" height="18" rx="4"/><path d="M5 13h22M10 10h.01M14 10h.01"/>',
    "book-open": '<path d="M5 5h7a4 4 0 0 1 4 4v18H9a4 4 0 0 0-4 4zM27 5h-7a4 4 0 0 0-4 4v18h7a4 4 0 0 1 4 4z"/>',
    "chart-no-axes-combined": '<path d="M5 27V5M5 27h22M9 22l5-6 5 3 7-10"/>',
    "check": '<path d="m7 16 6 6L26 8"/>',
    "chevron-down": '<path d="m8 12 8 8 8-8"/>',
    "code-2": '<path d="m21 9-7 7 7 7M11 9l7 7-7 7M18 5l-4 22"/>',
    "copy": '<rect x="10" y="10" width="17" height="17" rx="3"/><path d="M5 22V8a3 3 0 0 1 3-3h14"/>',
    "external-link": '<path d="M18 5h9v9M12 20 27 5M27 19v6a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h6"/>',
    "folder-git-2": '<path d="M4 7h9l3 3h12v17H4z"/><circle cx="12" cy="19" r="2"/><circle cx="22" cy="19" r="2"/><path d="M12 17v-4h10v4"/>',
    "github": '<path d="M16 4a12 12 0 0 0-3.8 23.4v-3.2c-2.6.6-3.2-1.1-3.2-1.1-.4-1.1-1.1-1.4-1.1-1.4-.9-.6.1-.6.1-.6 1 0 1.5 1 1.5 1 .9 1.5 2.4 1.1 3 0.8.1-.6.3-1.1.6-1.4-2.1-.2-4.3-1.1-4.3-4.7 0-1 .4-1.9 1-2.6-.1-.2-.4-1.2.1-2.6 0 0 .8-.3 2.7 1a9.4 9.4 0 0 1 5 0c1.9-1.3 2.7-1 2.7-1 .5 1.4.2 2.4.1 2.6.6.7 1 1.6 1 2.6 0 3.6-2.2 4.5-4.3 4.7.3.3.6.8.6 1.6v4.3A12 12 0 0 0 16 4z"/>',
    "heart": '<path d="M16 27S5 20.5 5 13a6 6 0 0 1 11-4 6 6 0 0 1 11 4c0 7.5-11 14-11 14z"/>',
    "bookmark": '<path d="M8 5h16v23l-8-5-8 5z"/>',
    "layout-dashboard": '<rect x="4" y="4" width="10" height="11" rx="2"/><rect x="18" y="4" width="10" height="7" rx="2"/><rect x="18" y="15" width="10" height="13" rx="2"/><rect x="4" y="19" width="10" height="9" rx="2"/>',
    "log-out": '<path d="M12 5H7a3 3 0 0 0-3 3v16a3 3 0 0 0 3 3h5M20 16H9M16 10l6 6-6 6"/>',
    "menu": '<path d="M5 9h22M5 16h22M5 23h22"/>',
    "moon": '<path d="M27 18.5A12 12 0 0 1 13.5 5 10 10 0 1 0 27 18.5z"/>',
    "panel-left-close": '<rect x="4" y="4" width="24" height="24" rx="3"/><path d="M10 4v24M15 11l-4 5 4 5"/>',
    "panel-left-open": '<rect x="4" y="4" width="24" height="24" rx="3"/><path d="M10 4v24M15 11l4 5-4 5"/>',
    "plus": '<path d="M16 7v18M7 16h18"/>',
    "refresh-cw": '<path d="M27 16a11 11 0 0 1-19 7l-3-3M5 27v-7h7M5 16A11 11 0 0 1 24 9l3 3M27 5v7h-7"/>',
    "settings-2": '<circle cx="16" cy="16" r="5"/><path d="M16 3v4M16 25v4M3 16h4M25 16h4M6.8 6.8l2.8 2.8M22.4 22.4l2.8 2.8M25.2 6.8l-2.8 2.8M9.6 22.4l-2.8 2.8"/>',
    "sun": '<circle cx="16" cy="16" r="6"/><path d="M16 2v5M16 25v5M2 16h5M25 16h5M6.1 6.1l3.5 3.5M22.4 22.4l3.5 3.5M25.9 6.1l-3.5 3.5M9.6 22.4l-3.5 3.5"/>',
    "trash-2": '<path d="M5 8h22M10 8V5h12v3M25 8l-2 19H9L7 8M13 13v9M19 13v9"/>',
    "user": '<circle cx="16" cy="10" r="6"/><path d="M5 29a11 11 0 0 1 22 0"/>',
    "x": '<path d="M8 8l16 16M24 8 8 24"/>'
  };

  function render() {
    document.querySelectorAll("[data-icon]").forEach(function (target) {
      var name = target.getAttribute("data-icon");
      if (!paths[name]) return;
      var svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("viewBox", "0 0 32 32");
      svg.setAttribute("fill", "none");
      svg.setAttribute("stroke", "currentColor");
      svg.setAttribute("stroke-width", "2.2");
      svg.setAttribute("stroke-linecap", "round");
      svg.setAttribute("stroke-linejoin", "round");
      svg.setAttribute("aria-hidden", "true");
      svg.setAttribute("focusable", "false");
      svg.classList.add("icon");
      target.classList.forEach(function (className) {
        svg.classList.add(className);
      });
      svg.innerHTML = paths[name];
      target.replaceWith(svg);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", render, { once: true });
  } else {
    render();
  }
})();
