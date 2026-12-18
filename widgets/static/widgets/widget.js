(function () {
  "use strict";

  var UUID_PATTERN =
    /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

  function isValidPublicId(publicId) {
    return typeof publicId === "string" && UUID_PATTERN.test(publicId);
  }

  function scriptBase(scriptUrl) {
    var url = new URL(scriptUrl, window.location.href);
    return url.origin;
  }

  function configurationUrl(apiBase, publicId) {
    if (!isValidPublicId(publicId)) {
      throw new Error("Invalid widget identifier.");
    }
    return apiBase.replace(/\/$/, "") + "/api/v1/widgets/" + publicId + "/";
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = {
      isValidPublicId: isValidPublicId,
      configurationUrl: configurationUrl,
      repositoryIdentity: repositoryIdentity,
    };
  }
  if (typeof window === "undefined" || typeof document === "undefined") return;

  var initializedContainers = "glintWidgetInitialized";
  var floatingId = "glint-widget-floating";
  var previewMode = false;

  function repositoryLink(value) {
    try {
      var url = new URL(value);
      if (
        url.protocol === "https:" &&
        (url.hostname === "github.com" || url.hostname === "www.github.com")
      ) return url.href;
    } catch (error) {}
    return null;
  }

  function repositoryIdentity(value) {
    var link = repositoryLink(value);
    if (!link) return "";
    var parts = new URL(link).pathname.split("/").filter(Boolean);
    return parts.length >= 2 ? parts[0] + "/" + parts[1] : "";
  }

  function icon(name) {
    var svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("focusable", "false");
    svg.classList.add("glint-icon");
    var path;
    if (name === "github") {
      svg.setAttribute("viewBox", "0 0 16 16");
      path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d", "M8 0C3.58 0 0 3.64 0 8.13c0 3.59 2.29 6.63 5.47 7.71.4.08.55-.18.55-.39 0-.19-.01-.83-.01-1.5-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.59 1.23.83.72 1.22 1.87.88 2.33.67.07-.52.28-.88.51-1.08-1.78-.21-3.64-.9-3.64-4 0-.88.31-1.61.82-2.18-.08-.21-.36-1.04.08-2.16 0 0 .67-.22 2.2.83A7.5 7.5 0 0 1 8 4.84c.68 0 1.36.09 2 .27 1.53-1.05 2.2-.83 2.2-.83.44 1.12.16 1.95.08 2.16.51.57.82 1.29.82 2.18 0 3.11-1.87 3.79-3.65 4 .29.25.54.74.54 1.49 0 1.08-.01 1.95-.01 2.22 0 .21.15.47.55.39A8.03 8.03 0 0 0 16 8.13C16 3.64 12.42 0 8 0Z");
      path.setAttribute("fill", "currentColor");
      svg.appendChild(path);
    } else if (name === "star") {
      path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d", "m12 2.7 2.8 5.68 6.27.91-4.54 4.42 1.07 6.24L12 17l-5.6 2.95 1.07-6.24-4.54-4.42 6.27-.91L12 2.7Z");
      path.setAttribute("fill", "none");
      path.setAttribute("stroke", "currentColor");
      path.setAttribute("stroke-width", "1.7");
      path.setAttribute("stroke-linejoin", "round");
      svg.appendChild(path);
    } else if (name === "close") {
      path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d", "M6 6l12 12M18 6 6 18");
      path.setAttribute("fill", "none");
      path.setAttribute("stroke", "currentColor");
      path.setAttribute("stroke-width", "1.8");
      path.setAttribute("stroke-linecap", "round");
      svg.appendChild(path);
    } else if (name === "external") {
      path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d", "M14 5h5v5M19 5l-8 8M19 13v6H5V5h6");
      path.setAttribute("fill", "none");
      path.setAttribute("stroke", "currentColor");
      path.setAttribute("stroke-width", "1.8");
      path.setAttribute("stroke-linecap", "round");
      path.setAttribute("stroke-linejoin", "round");
      svg.appendChild(path);
    } else {
      path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d", "M5 12h14M12 5l7 7-7 7");
      path.setAttribute("fill", "none");
      path.setAttribute("stroke", "currentColor");
      path.setAttribute("stroke-width", "1.8");
      path.setAttribute("stroke-linecap", "round");
      path.setAttribute("stroke-linejoin", "round");
      svg.appendChild(path);
    }
    return svg;
  }

  function sendEvent(apiBase, publicId, eventType) {
    if (previewMode || !isValidPublicId(publicId)) return;
    fetch(apiBase.replace(/\/$/, "") + "/api/v1/widgets/" + publicId + "/events/", {
      method: "POST",
      credentials: "omit",
      keepalive: true,
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ event_type: eventType, origin: window.location.origin }),
    }).catch(function () {});
  }

  function applyStyles(shadow, cssUrl) {
    var style = document.createElement("style");
    style.textContent =
      ":host{display:block;width:100%;max-width:100%;color:#18181b;font-family:Inter,ui-sans-serif,-apple-system,BlinkMacSystemFont,\"Segoe UI\",sans-serif}:host([data-glint-mode=floating]){position:fixed;right:16px;bottom:16px;z-index:2147483000;width:min(380px,calc(100vw - 32px))}" +
      ":host([data-theme=dark]){color:#fafafa}" +
      "*{box-sizing:border-box}[hidden]{display:none!important}" +
      ".glint-floating{display:flex;flex-direction:column;align-items:flex-end;gap:10px;width:100%}" +
      ".glint-card{width:100%;overflow:hidden;border:1px solid #e4e4e7;border-radius:16px;background:#fff;box-shadow:0 24px 64px rgba(24,24,27,.16)}" +
      ":host([data-theme=dark]) .glint-card{border-color:#303036;background:#18181b;color:#fafafa}" +
      ".glint-card--floating{max-width:380px;transform-origin:bottom right;transition:opacity 160ms ease,transform 160ms ease}" +
      ".glint-card--floating.is-open{opacity:1;transform:translateY(0) scale(1)}" +
      ".glint-card--inline{max-width:620px}" +
      ".glint-card__header{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:68px;padding:14px 16px;border-bottom:1px solid #e4e4e7}" +
      ".glint-card__brand{display:flex;align-items:center;gap:10px;min-width:0}.glint-card__brand>div:last-child{min-width:0}" +
      ".glint-mark{display:grid;width:34px;height:34px;place-items:center;border:1px solid #e4e4e7;border-radius:9px;background:#fafafa}" +
      ".glint-icon{width:16px;height:16px}.glint-eyebrow{margin:0 0 2px;color:#71717a;font-size:11px;font-weight:600;text-transform:uppercase}.glint-title{overflow:hidden;margin:0;font-size:14px;text-overflow:ellipsis;white-space:nowrap}" +
      ".glint-close{display:grid;width:32px;height:32px;padding:0;place-items:center;border:0;border-radius:8px;background:transparent;color:#71717a;cursor:pointer}" +
      ".glint-card__body{display:grid;gap:14px;padding:18px 16px 16px}.glint-headline{margin:0;font-size:18px;font-weight:680;line-height:1.25}" +
      ".glint-repository{display:grid;grid-template-columns:34px minmax(0,1fr) auto;align-items:center;gap:10px;padding:10px;border:1px solid #e4e4e7;border-radius:11px;background:#fafafa}" +
      ".glint-repository__icon{display:grid;width:34px;height:34px;place-items:center;border:1px solid #e4e4e7;border-radius:8px;background:#fff}.glint-repository__copy{min-width:0}.glint-repository__name,.glint-repository__identity{overflow:hidden;margin:0;text-overflow:ellipsis;white-space:nowrap}.glint-repository__identity{color:#71717a;font-family:monospace;font-size:11px}.glint-stars{display:flex;align-items:center;gap:4px;color:#71717a;font:11px monospace}" +
      ".glint-action{display:flex;align-items:center;justify-content:center;gap:8px;min-height:42px;padding:9px 12px;border:1px solid #18181b;border-radius:10px;background:#18181b;color:#fff;font-size:13px;font-weight:650;text-decoration:none}.glint-action .glint-icon:last-child{margin-left:auto}" +
      ".glint-actions{display:grid;gap:8px}.glint-view-repository{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:38px;width:100%;border:1px solid #e4e4e7;border-radius:10px;background:#fafafa;color:#18181b;font-size:12px;font-weight:600;text-decoration:none}.glint-view-repository::after{content:'↗';color:#71717a}.glint-view-repository:hover{border-color:#d4d4d8;background:#fff}.glint-view-repository:active{transform:scale(.985)}.glint-view-repository[aria-disabled=true]{opacity:.55;pointer-events:none}" +
      ".glint-card__footer{display:flex;justify-content:center;padding:9px 16px 11px;border-top:1px solid #e4e4e7;color:#a1a1aa;font-size:10px}" +
      ".glint-launcher{display:inline-flex;align-items:center;gap:8px;min-height:38px;padding:7px 12px 7px 9px;border:1px solid #d4d4d8;border-radius:999px;background:#fff;color:#18181b;box-shadow:0 8px 24px rgba(24,24,27,.14);font:650 12px/1 sans-serif;cursor:pointer}" +
      ".glint-card--state{display:flex;align-items:center;gap:10px;padding:12px}.glint-state{margin:0;color:#71717a;font-size:12px}" +
      "button:focus-visible,a:focus-visible{outline:3px solid #6366f1;outline-offset:2px}" +
      "@media(max-width:480px){:host([data-glint-mode=floating]){right:12px;bottom:max(12px,env(safe-area-inset-bottom));left:12px;width:auto}.glint-card--floating{max-height:calc(100dvh - 24px - env(safe-area-inset-top) - env(safe-area-inset-bottom));overflow-y:auto;overscroll-behavior:contain}.glint-launcher{min-height:44px;margin-left:auto}.glint-card__header{padding:12px 13px}.glint-card__body{padding:15px 13px 13px}.glint-action,.glint-view-repository{min-height:44px}}";
    shadow.appendChild(style);
    fetch(cssUrl, { credentials: "omit" })
      .then(function (response) { return response.ok ? response.text() : ""; })
      .then(function (css) { if (css) style.textContent = css; })
      .catch(function () {});
  }

  function createStateCard(text, theme) {
    var card = document.createElement("section");
    card.className = "glint-card glint-card--state";
    card.setAttribute("role", "status");
    var mark = document.createElement("div");
    mark.className = "glint-mark";
    mark.appendChild(icon("github"));
    var copy = document.createElement("p");
    copy.className = "glint-state";
    copy.textContent = text;
    card.append(mark, copy);
    return card;
  }

  function repositorySection(configuration) {
    var section = document.createElement("div");
    section.className = "glint-repository";
    var repoIcon = document.createElement("div");
    repoIcon.className = "glint-repository__icon";
    repoIcon.appendChild(icon("github"));
    var copy = document.createElement("div");
    copy.className = "glint-repository__copy";
    var name = document.createElement("p");
    name.className = "glint-repository__name";
    name.textContent = configuration.project.name || "Project";
    name.title = configuration.project.name || "Project";
    var identity = document.createElement("p");
    identity.className = "glint-repository__identity";
    identity.textContent = repositoryIdentity(configuration.project.repository_url) || "GitHub repository";
    identity.title = identity.textContent;
    copy.append(name, identity);
    section.append(repoIcon, copy);
    if (configuration.widget.show_star_count && Number.isFinite(Number(configuration.project.star_count))) {
      var stars = document.createElement("div");
      stars.className = "glint-stars";
      stars.title = configuration.project.star_count + " stars";
      stars.append(icon("star"), document.createTextNode(String(configuration.project.star_count)));
      section.appendChild(stars);
    }
    return section;
  }

  function actionLink(configuration) {
    var repositoryUrl = repositoryLink(configuration.project.repository_url);
    var action = document.createElement("a");
    action.className = "glint-action";
    action.append(icon("github"), document.createTextNode(configuration.widget.button_label || "Star on GitHub"));
    if (repositoryUrl) {
      action.href = repositoryUrl;
      action.target = "_blank";
      action.rel = "noopener noreferrer";
      action.appendChild(icon("external"));
      action.setAttribute("aria-label", (configuration.widget.button_label || "Star on GitHub") + " on GitHub (opens in a new tab)");
    } else {
      action.setAttribute("aria-disabled", "true");
      action.removeAttribute("href");
    }
    return action;
  }

  function viewRepositoryLink(configuration) {
    var repositoryUrl = repositoryLink(configuration.project.repository_url);
    var action = document.createElement("a");
    action.className = "glint-view-repository";
    action.textContent = "View repository";
    if (repositoryUrl) {
      action.href = repositoryUrl;
      action.target = "_blank";
      action.rel = "noopener noreferrer";
    } else {
      action.setAttribute("aria-disabled", "true");
      action.removeAttribute("href");
    }
    return action;
  }

  function cardMarkup(host, configuration, floating, publicId, apiBase, cssUrl) {
    var card = document.createElement("section");
    card.className = floating ? "glint-card glint-card--floating" : "glint-card glint-card--inline";
    card.setAttribute("aria-labelledby", "glint-title");

    var header = document.createElement("header");
    header.className = "glint-card__header";
    var brand = document.createElement("div");
    brand.className = "glint-card__brand";
    var mark = document.createElement("div");
    mark.className = "glint-mark";
    mark.appendChild(icon("github"));
    var headingCopy = document.createElement("div");
    var eyebrow = document.createElement("p");
    eyebrow.className = "glint-eyebrow";
    eyebrow.textContent = "Support this project";
    var title = document.createElement("h2");
    title.className = "glint-title";
    title.id = "glint-title";
    title.textContent = configuration.project.name || "Project";
    headingCopy.append(eyebrow, title);
    brand.append(mark, headingCopy);
    header.appendChild(brand);

    if (floating) {
      var close = document.createElement("button");
      close.className = "glint-close";
      close.type = "button";
      close.setAttribute("aria-label", "Close Glint widget");
      close.appendChild(icon("close"));
      close.addEventListener("click", function () {
        card.dispatchEvent(new CustomEvent("glint-close"));
      });
      header.appendChild(close);
    }

    var body = document.createElement("div");
    body.className = "glint-card__body";
    var headline = document.createElement("p");
    headline.className = "glint-headline";
    headline.textContent = configuration.widget.message || "Enjoying this project?";
    body.append(headline, repositorySection(configuration));

    var action = actionLink(configuration);
    action.addEventListener("click", function () {
      sendEvent(apiBase, publicId, "click");
      scheduleReturnRefresh(host, publicId, apiBase, cssUrl, floating);
    });
    var actions = document.createElement("div");
    actions.className = "glint-actions";
    actions.append(action, viewRepositoryLink(configuration));
    body.appendChild(actions);

    var footer = document.createElement("footer");
    footer.className = "glint-card__footer";
    var attribution = document.createElement("span");
    attribution.textContent = "Built with Glint";
    footer.appendChild(attribution);

    card.append(header, body, footer);
    return card;
  }

  function addStyles(shadow, cssUrl) {
    applyStyles(shadow, cssUrl);
  }

  function renderInline(host, configuration, cssUrl, publicId, apiBase) {
    var shadow = host.shadowRoot || host.attachShadow({ mode: "open" });
    shadow.replaceChildren();
    addStyles(shadow, cssUrl);
    host.setAttribute("data-theme", configuration.widget.theme === "dark" ? "dark" : "light");
    shadow.appendChild(cardMarkup(host, configuration, false, publicId, apiBase, cssUrl));
  }

  function sendImpressionOnce(host, apiBase, publicId) {
    if (host.__glintImpressionSent) return;
    host.__glintImpressionSent = true;
    sendEvent(apiBase, publicId, "impression");
  }

  function refreshWidget(host, publicId, apiBase, cssUrl, floating) {
    fetch(configurationUrl(apiBase, publicId) + "?refresh=1", {
      credentials: "omit",
      headers: { Accept: "application/json" },
    }).then(function (response) {
      if (!response.ok) throw new Error("Widget refresh unavailable");
      return response.json();
    }).then(function (configuration) {
      if (!configuration || !configuration.project || !configuration.widget) return;
      if (floating) renderFloating(host, configuration, cssUrl, publicId, apiBase);
      else renderInline(host, configuration, cssUrl, publicId, apiBase);
    }).catch(function () {});
  }

  function scheduleReturnRefresh(host, publicId, apiBase, cssUrl, floating) {
    host.__glintGitHubReturnPending = true;
    window.setTimeout(function () {
      host.__glintGitHubReturnPending = false;
    }, 12000);
    [1500, 4000, 9000].forEach(function (delay) {
      window.setTimeout(function () {
        if (host.__glintGitHubReturnPending) {
          refreshWidget(host, publicId, apiBase, cssUrl, floating);
        }
      }, delay);
    });
  }

  function addReturnRefreshListeners(host, publicId, apiBase, cssUrl, floating) {
    if (host.__glintReturnListeners) return;
    host.__glintReturnListeners = true;
    window.addEventListener("focus", function () {
      if (host.__glintGitHubReturnPending) {
        refreshWidget(host, publicId, apiBase, cssUrl, floating);
      }
    });
    document.addEventListener("visibilitychange", function () {
      if (document.visibilityState === "visible" && host.__glintGitHubReturnPending) {
        refreshWidget(host, publicId, apiBase, cssUrl, floating);
      }
    });
  }

  function renderFloating(host, configuration, cssUrl, publicId, apiBase) {
    var shadow = host.shadowRoot || host.attachShadow({ mode: "open" });
    shadow.replaceChildren();
    addStyles(shadow, cssUrl);
    host.setAttribute("data-theme", configuration.widget.theme === "dark" ? "dark" : "light");

    var panel = document.createElement("div");
    panel.className = "glint-floating";
    var card = cardMarkup(host, configuration, true, publicId, apiBase, cssUrl);
    card.hidden = true;

    var launcher = document.createElement("button");
    launcher.className = "glint-launcher";
    launcher.type = "button";
    launcher.setAttribute("aria-expanded", "true");
    launcher.setAttribute("aria-controls", "glint-card");
    launcher.append(icon("github"));
    var launcherLabel = document.createElement("span");
    launcherLabel.textContent = "Support";
    launcher.appendChild(launcherLabel);
    launcher.hidden = false;
    launcher.setAttribute("aria-expanded", "false");

    card.id = "glint-card";
    panel.append(card, launcher);
    shadow.appendChild(panel);

    function closeCard() {
      card.classList.remove("is-open");
      card.classList.add("is-closing");
      window.setTimeout(function () {
        card.hidden = true;
        card.classList.remove("is-closing");
        launcher.hidden = false;
        launcher.setAttribute("aria-expanded", "false");
        launcher.focus();
      }, 160);
    }
    function openCard() {
      launcher.hidden = true;
      card.hidden = false;
      card.classList.remove("is-closing");
      requestAnimationFrame(function () {
        card.classList.add("is-open");
        var closeButton = card.querySelector(".glint-close");
        if (closeButton) closeButton.focus();
      });
      launcher.setAttribute("aria-expanded", "true");
    }

    card.addEventListener("glint-close", closeCard);
    launcher.addEventListener("click", openCard);
    card.addEventListener("keydown", function (event) {
      if (event.key === "Escape") {
        event.preventDefault();
        closeCard();
      }
    });
  }

  function createState(host, text, cssUrl) {
    var shadow = host.shadowRoot || host.attachShadow({ mode: "open" });
    shadow.replaceChildren();
    addStyles(shadow, cssUrl);
    shadow.appendChild(createStateCard(text));
  }

  function loadWidget(host, publicId, apiBase, cssUrl, floating) {
    if (!isValidPublicId(publicId)) {
      createState(host, "Glint widget unavailable: invalid widget identifier.", cssUrl);
      return;
    }
    createState(host, "Loading Glint...", cssUrl);
    var controller = typeof AbortController === "function" ? new AbortController() : null;
    var timeout = controller ? window.setTimeout(function () { controller.abort(); }, 8000) : null;
    fetch(configurationUrl(apiBase, publicId), {
      credentials: "omit",
      signal: controller ? controller.signal : undefined,
      headers: { Accept: "application/json" },
    }).then(function (response) {
      if (!response.ok) throw new Error("Widget unavailable");
      return response.json();
    }).then(function (configuration) {
      if (!configuration || !configuration.project || !configuration.widget) throw new Error("Invalid widget");
      if (floating) renderFloating(host, configuration, cssUrl, publicId, apiBase);
      else renderInline(host, configuration, cssUrl, publicId, apiBase);
      addReturnRefreshListeners(host, publicId, apiBase, cssUrl, floating);
      sendImpressionOnce(host, apiBase, publicId);
    }).catch(function () {
      createState(host, "Glint widget unavailable.", cssUrl);
    }).finally(function () {
      if (timeout) window.clearTimeout(timeout);
    });
  }

  function initialize() {
    var script = document.currentScript || document.querySelector('script[src*="/static/widgets/widget.js"]');
    if (!script) return;
    previewMode = script.getAttribute("data-glint-preview") === "1";
    var apiBase = script.getAttribute("data-glint-api-base") || scriptBase(script.src);
    var scriptUrl = new URL(script.src, window.location.href);
    var cssUrl = scriptUrl.origin + scriptUrl.pathname.replace(/widget\.js$/, "widget.css");
    var inlineContainers = document.querySelectorAll("[data-glint-widget]");
    for (var i = 0; i < inlineContainers.length; i++) {
      var container = inlineContainers[i];
      if (container[initializedContainers]) continue;
      container[initializedContainers] = true;
      loadWidget(container, container.getAttribute("data-glint-widget"), apiBase, cssUrl, false);
    }
    var floatingIdValue = script.getAttribute("data-glint-id") || script.getAttribute("data-widget-id");
    if (floatingIdValue && script.getAttribute("data-glint-position") === "floating") {
      if (document.getElementById(floatingId)) return;
      var host = document.createElement("div");
      host.id = floatingId;
      host.setAttribute("data-glint-mode", "floating");
      function positionHost() {
        var mobile = window.matchMedia && window.matchMedia("(max-width: 480px)").matches;
        host.style.position = "fixed";
        host.style.zIndex = "2147483000";
        host.style.pointerEvents = "auto";
        host.style.boxSizing = "border-box";
        if (mobile) {
          host.style.left = "12px";
          host.style.right = "12px";
          host.style.bottom = "max(12px, env(safe-area-inset-bottom))";
          host.style.width = "auto";
        } else {
          host.style.left = "auto";
          host.style.right = "16px";
          host.style.bottom = "16px";
          host.style.width = "min(380px, calc(100vw - 32px))";
        }
      }
      positionHost();
      window.addEventListener("resize", positionHost);
      document.body.appendChild(host);
      loadWidget(host, floatingIdValue, apiBase, cssUrl, true);
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", initialize, { once: true });
  else initialize();
})();
