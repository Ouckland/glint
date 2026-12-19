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
    var icon = button.querySelector(".community-icon use");
    if (icon) {
      var spriteUrl = icon.getAttribute("href").split("#")[0];
      icon.setAttribute(
        "href",
        spriteUrl +
          "#" +
          (kind === "like" ? "heart" : "bookmark") +
          (active ? "-fill" : "")
      );
    }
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

  async function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      try {
        await navigator.clipboard.writeText(text);
        return;
      } catch (error) {
        // Fall through when clipboard permissions are unavailable.
      }
    }

    var input = document.createElement("textarea");
    input.value = text;
    input.setAttribute("readonly", "");
    input.style.position = "fixed";
    input.style.opacity = "0";
    document.body.appendChild(input);
    input.select();
    var copied = document.execCommand("copy");
    input.remove();
    if (!copied) throw new Error("The project link could not be copied.");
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

  document.querySelectorAll("[data-share-button]").forEach(function (button) {
    button.addEventListener("click", async function () {
      var engagement = button.closest(".community-engagement");
      var status = engagement && engagement.querySelector(
        ".community-interaction-status"
      );
      if (!status || button.disabled) return;

      var url = new URL(button.dataset.shareUrl, window.location.origin).href;
      var shareData = {
        title: button.dataset.shareTitle,
        text: button.dataset.shareText,
        url: url
      };
      button.disabled = true;
      status.classList.remove("is-error");

      try {
        if (navigator.share) {
          try {
            await navigator.share(shareData);
            status.textContent = "Project shared.";
            return;
          } catch (error) {
            if (error instanceof Error && error.name === "AbortError") return;
          }
        }
        await copyText(url);
        status.textContent = "Project link copied.";
      } catch (error) {
        status.textContent =
          error instanceof Error
            ? error.message
            : "The project link could not be shared.";
        status.classList.add("is-error");
      } finally {
        button.disabled = false;
      }
    });
  });

  document.querySelectorAll("[data-avatar-dropzone]").forEach(function (zone) {
    var fileInput = zone.querySelector('input[type="file"]');
    var browseButton = zone.querySelector("[data-avatar-browse]");
    var preview = zone.querySelector("[data-avatar-preview]");
    var placeholder = zone.querySelector("[data-avatar-placeholder]");
    var fileStatus = zone.querySelector("[data-avatar-file-status]");
    var clearInput = zone.querySelector('input[type="checkbox"][name$="-clear"]');
    if (!fileInput || !preview || !placeholder || !fileStatus) return;

    fileInput.setAttribute("accept", "image/*");
    var originalPreview = preview.getAttribute("src") || "";
    var previewUrl = "";

    function showFile(file) {
      if (file.type && !file.type.startsWith("image/")) {
        fileInput.value = "";
        if (previewUrl) URL.revokeObjectURL(previewUrl);
        previewUrl = "";
        preview.src = originalPreview;
        var showOriginal = originalPreview && !(clearInput && clearInput.checked);
        preview.hidden = !showOriginal;
        placeholder.hidden = Boolean(showOriginal);
        fileStatus.textContent = "Choose an image file.";
        fileStatus.classList.add("is-error");
        return;
      }

      if (clearInput) clearInput.checked = false;
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      previewUrl = URL.createObjectURL(file);
      preview.src = previewUrl;
      preview.hidden = false;
      placeholder.hidden = true;
      fileStatus.textContent = "Selected: " + file.name;
      fileStatus.classList.remove("is-error");
    }

    fileInput.addEventListener("change", function () {
      if (fileInput.files && fileInput.files.length) showFile(fileInput.files[0]);
    });

    if (browseButton) {
      browseButton.addEventListener("click", function () {
        fileInput.click();
      });
    }

    zone.addEventListener("click", function (event) {
      if (!event.target.closest("button, a, input, label")) fileInput.click();
    });

    ["dragenter", "dragover"].forEach(function (eventName) {
      zone.addEventListener(eventName, function (event) {
        event.preventDefault();
        zone.classList.add("is-dragging");
      });
    });

    zone.addEventListener("dragleave", function (event) {
      if (!zone.contains(event.relatedTarget)) zone.classList.remove("is-dragging");
    });

    zone.addEventListener("drop", function (event) {
      event.preventDefault();
      zone.classList.remove("is-dragging");
      var file = event.dataTransfer.files[0];
      if (!file) return;

      var transfer = new DataTransfer();
      transfer.items.add(file);
      fileInput.files = transfer.files;
      fileInput.dispatchEvent(new Event("change", { bubbles: true }));
    });

    if (clearInput) {
      clearInput.addEventListener("change", function () {
        if (fileInput.files.length) return;
        if (clearInput.checked) {
          preview.hidden = true;
          placeholder.hidden = false;
          fileStatus.textContent = "Photo will be removed when you save.";
        } else {
          preview.src = originalPreview;
          preview.hidden = !originalPreview;
          placeholder.hidden = Boolean(originalPreview);
          fileStatus.textContent = originalPreview
            ? "Current photo"
            : "PNG, JPG, or WebP";
        }
        fileStatus.classList.remove("is-error");
      });
    }
  });
})();
