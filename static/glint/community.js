(function () {
  function setStatus(form, message, isError) {
    var status = form.closest(".community-engagement").querySelector(
      ".community-interaction-status"
    );
    if (!status) return;
    status.textContent = message;
    status.classList.toggle("is-error", Boolean(isError));
  }

  function updateButton(form, active, count) {
    var button = form.querySelector("button[type=submit]");
    var action = form.querySelector('input[name="action"]');
    var label = form.querySelector("[data-engagement-label]");
    var countLabel = form.querySelector("[data-engagement-count]");
    var kind = form.dataset.engagementKind;
    if (!button || !action || !label) return;

    button.setAttribute("aria-pressed", String(active));
    button.classList.toggle("is-active", active);
    if (kind === "like") {
      label.textContent = active ? "Supported" : "Support";
      action.value = active ? "unlike" : "like";
      button.setAttribute(
        "aria-label",
        (active ? "Remove support" : "Support this project") +
          "; " +
          count +
          " support" +
          (count === 1 ? "" : "s")
      );
      if (countLabel) countLabel.textContent = String(count);
    } else {
      label.textContent = active ? "Saved" : "Save";
      action.value = active ? "unbookmark" : "bookmark";
      button.setAttribute(
        "aria-label",
        active ? "Remove from saved projects" : "Save project"
      );
    }
    button.title =
      kind === "like"
        ? active
          ? "Remove your support"
          : "Support this project"
        : active
          ? "Remove from saved projects"
          : "Save project";
  }

  document.querySelectorAll("[data-engagement-form]").forEach(function (form) {
    form.addEventListener("submit", async function (event) {
      event.preventDefault();
      var button = form.querySelector("button[type=submit]");
      if (!button || button.disabled) return;

      button.disabled = true;
      button.setAttribute("aria-busy", "true");
      form.classList.add("is-loading");
      setStatus(form, "Updating…", false);

      try {
        var csrf = form.querySelector('input[name="csrfmiddlewaretoken"]');
        var response = await fetch(form.getAttribute("action"), {
          method: "POST",
          body: new FormData(form),
          credentials: "same-origin",
          headers: {
            Accept: "application/json",
            "X-Requested-With": "XMLHttpRequest",
            "X-CSRFToken": csrf ? csrf.value : ""
          }
        });
        var result = await response.json();
        if (!response.ok) {
          throw new Error(result.error || "That action could not be completed.");
        }

        updateButton(form, result.active, result.count);
        setStatus(form, result.message, false);
        if (
          form.dataset.removeOnInactive === "true" &&
          result.active === false
        ) {
          var card = form.closest("[data-project-card]");
          var grid = card && card.parentElement;
          if (card) card.remove();
          if (grid && !grid.querySelector("[data-project-card]")) {
            window.location.reload();
          }
        }
      } catch (error) {
        setStatus(
          form,
          error instanceof Error
            ? error.message
            : "A network error prevented that action.",
          true
        );
      } finally {
        button.disabled = false;
        button.removeAttribute("aria-busy");
        form.classList.remove("is-loading");
      }
    });
  });
})();
