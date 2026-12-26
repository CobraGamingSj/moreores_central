document.addEventListener("DOMContentLoaded", function () {
  document.querySelectorAll("[data-password-toggle]").forEach(function (button) {
    const input = button.parentElement.querySelector("input");
    if (!input) return;

    const label = button.dataset.passwordLabel || "password";
    button.classList.add("password-toggle");
    button.innerHTML = '<svg class="password-eye" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/><path class="password-eye-slash" d="m4 4 16 16"/></svg>';
    button.setAttribute("aria-label", "Show " + label);
    button.setAttribute("aria-pressed", "false");
    button.addEventListener("click", function () {
      const showPassword = input.type === "password";
      input.type = showPassword ? "text" : "password";
      button.setAttribute("aria-label", (showPassword ? "Hide " : "Show ") + label);
      button.setAttribute("aria-pressed", String(showPassword));
      button.dataset.passwordVisible = String(showPassword);
    });
  });
});
