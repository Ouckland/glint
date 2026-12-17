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
    };
  }

  if (typeof window === "undefined" || typeof document === "undefined") {
    return;
  }

  var initializedContainers = "glintWidgetInitialized";
  var floatingId = "glint-widget-floating";

  function createState(host, theme, text) {
    var shadow = host.shadowRoot || host.attachShadow({ mode: "open" });
    host.setAttribute("data-theme", theme === "dark" ? "dark" : "light");
    shadow.replaceChildren();
    var style = document.createElement("style");
    style.textContent =
      ":host{display:block;max-width:100%;font-family:system-ui,sans-serif}" +
      ":host([data-theme=dark]){color:#f8fafc}:host([data-theme=light]){color:#172033}" +
      ".glint-widget{box-sizing:border-box;width:100%;max-width:420px;padding:16px;border:1px solid #d8dde7;border-radius:12px;background:#fff}" +
      ":host([data-theme=dark]) .glint-widget{background:#172033;border-color:#475569}" +
      ".glint-state{margin:0;font-size:14px}";
    var card = document.createElement("section");
    card.className = "glint-widget";
    var state = document.createElement("p");
    state.className = "glint-state";
    state.textContent = text;
    card.appendChild(state);
    shadow.append(style, card);
  }

  function applyStyles(shadow, host, cssUrl) {
    var style = document.createElement("style");
    style.textContent =
      ":host{display:block;max-width:100%;font-family:system-ui,-apple-system,BlinkMacSystemFont,\"Segoe UI\",sans-serif}" +
      ".glint-widget{box-sizing:border-box;width:100%;max-width:420px;padding:16px;border:1px solid #d8dde7;border-radius:12px;background:#fff;color:#172033}" +
      ":host([data-theme=dark]) .glint-widget{background:#172033;border-color:#475569;color:#f8fafc}" +
      ".glint-project{margin:0 0 4px;font-size:14px;font-weight:700}.glint-message{margin:0 0 12px;color:#5d6678;font-size:14px}" +
      ":host([data-theme=dark]) .glint-message{color:#cbd5e1}.glint-action{display:inline-flex;align-items:center;justify-content:center;min-height:40px;padding:8px 14px;border:0;border-radius:8px;background:#2563eb;color:#fff;font:inherit;font-weight:700;text-decoration:none}" +
      ":host([data-theme=dark]) .glint-action{background:#60a5fa;color:#172033}.glint-action:focus-visible{outline:3px solid #f59e0b;outline-offset:3px}.glint-stars{margin-left:6px}";
    shadow.appendChild(style);

    fetch(cssUrl, { credentials: "omit" })
      .then(function (response) {
        if (!response.ok) {
          return;
        }
        return response.text();
      })
      .then(function (css) {
        if (css) {
          style.textContent = css;
        }
      })
      .catch(function () {});
  }

  function repositoryLink(value) {
    try {
      var url = new URL(value);
      if (
        url.protocol === "https:" &&
        (url.hostname === "github.com" || url.hostname === "www.github.com")
      ) {
        return url.href;
      }
    } catch (error) {}
    return null;
  }

  function sendEvent(apiBase, publicId, eventType) {
    if (!isValidPublicId(publicId)) {
      return;
    }
    var payload = JSON.stringify({
      event_type: eventType,
      origin: window.location.origin,
    });
    fetch(apiBase.replace(/\/$/, "") + "/api/v1/widgets/" + publicId + "/events/", {
      method: "POST",
      credentials: "omit",
      keepalive: true,
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: payload,
    }).catch(function () {});
  }

  function renderWidget(host, configuration, cssUrl, publicId, apiBase) {
    var theme = configuration.widget.theme === "dark" ? "dark" : "light";
    host.setAttribute("data-theme", theme);
    var shadow = host.shadowRoot || host.attachShadow({ mode: "open" });
    shadow.replaceChildren();
    applyStyles(shadow, host, cssUrl);

    var card = document.createElement("section");
    card.className = "glint-widget";

    var project = document.createElement("p");
    project.className = "glint-project";
    project.textContent = configuration.project.name;

    var message = document.createElement("p");
    message.className = "glint-message";
    message.textContent = configuration.widget.message;

    var repositoryUrl = repositoryLink(configuration.project.repository_url);
    var action = document.createElement("a");
    action.className = "glint-action";
    action.href = repositoryUrl || "#";
    action.target = "_blank";
    action.rel = "noopener noreferrer";
    action.setAttribute(
      "aria-label",
      configuration.widget.button_label +
        (repositoryUrl ? " on GitHub (opens in a new tab)" : "")
    );
    action.append(document.createTextNode(configuration.widget.button_label));

    if (
      configuration.widget.show_star_count &&
      Number.isFinite(Number(configuration.project.star_count))
    ) {
      var stars = document.createElement("span");
      stars.className = "glint-stars";
      stars.setAttribute("aria-label", configuration.project.star_count + " stars");
      stars.textContent = "★ " + configuration.project.star_count;
      action.append(stars);
    }

    if (!repositoryUrl) {
      action.removeAttribute("href");
      action.setAttribute("aria-disabled", "true");
    }

    action.addEventListener("click", function () {
      sendEvent(apiBase, publicId, "click");
    });

    card.append(project, message, action);
    shadow.appendChild(card);
  }

  function loadWidget(host, publicId, apiBase, cssUrl) {
    if (!isValidPublicId(publicId)) {
      createState(host, "light", "Glint widget unavailable: invalid widget identifier.");
      return;
    }

    createState(host, "light", "Loading Glint widget...");
    var controller =
      typeof AbortController === "function" ? new AbortController() : null;
    var timeout = controller
      ? window.setTimeout(function () {
          controller.abort();
        }, 8000)
      : null;

    fetch(configurationUrl(apiBase, publicId), {
      credentials: "omit",
      signal: controller ? controller.signal : undefined,
      headers: { Accept: "application/json" },
    })
      .then(function (response) {
        if (!response.ok) {
          throw new Error("Widget unavailable");
        }
        return response.json();
      })
      .then(function (configuration) {
        if (
          !configuration ||
          !configuration.project ||
          !configuration.widget
        ) {
          throw new Error("Invalid widget configuration");
        }
        renderWidget(host, configuration, cssUrl, publicId, apiBase);
        if (!host.__glintImpressionSent) {
          host.__glintImpressionSent = true;
          sendEvent(apiBase, publicId, "impression");
        }
      })
      .catch(function () {
        createState(host, "light", "Glint widget unavailable.");
      })
      .finally(function () {
        if (timeout) {
          window.clearTimeout(timeout);
        }
      });
  }

  function initialize() {
    var script =
      document.currentScript ||
      document.querySelector('script[src*="/static/widgets/widget.js"]');
    if (!script) {
      return;
    }

    var apiBase = script.getAttribute("data-glint-api-base");
    if (!apiBase) {
      apiBase = scriptBase(script.src);
    }
    var scriptUrl = new URL(script.src, window.location.href);
    var cssUrl =
      scriptUrl.origin +
      scriptUrl.pathname.replace(/widget\.js$/, "widget.css") +
      (scriptUrl.search || "");

    var inlineContainers = document.querySelectorAll("[data-glint-widget]");
    for (var index = 0; index < inlineContainers.length; index += 1) {
      var container = inlineContainers[index];
      if (container[initializedContainers]) {
        continue;
      }
      container[initializedContainers] = true;
      loadWidget(
        container,
        container.getAttribute("data-glint-widget"),
        apiBase,
        cssUrl
      );
    }

    var floatingIdValue =
      script.getAttribute("data-glint-id") ||
      script.getAttribute("data-widget-id");
    var floatingRequested =
      script.getAttribute("data-glint-position") === "floating";
    if (floatingIdValue && floatingRequested) {
      var existing = document.getElementById(floatingId);
      if (existing) {
        return;
      }
      var floatingHost = document.createElement("div");
      floatingHost.id = floatingId;
      floatingHost.style.cssText =
        "position:fixed;right:16px;bottom:16px;width:min(420px,calc(100vw - 32px));z-index:2147483000";
      document.body.appendChild(floatingHost);
      loadWidget(floatingHost, floatingIdValue, apiBase, cssUrl);
    }
  }

  function start() {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", initialize, { once: true });
    } else {
      initialize();
    }
  }

  start();
})();
