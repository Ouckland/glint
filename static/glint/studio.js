(function () {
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
