document.addEventListener("DOMContentLoaded", function () {
  document.querySelectorAll("[data-password-toggle]").forEach(function (button) {
    const input = button.parentElement.querySelector("input");
    if (!input) return;

    const label = button.dataset.passwordLabel || "password";
    button.classList.add("password-toggle");
    button.innerHTML = '<svg class="password-eye" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M2 12 5 8h3V6h8v2h3l3 4-3 4h-3v2H8v-2H5z"/><rect x="10" y="10" width="4" height="4" rx=".4"/><path class="password-eye-slash" d="m5 5 14 14"/></svg>';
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
