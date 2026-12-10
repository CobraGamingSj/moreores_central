document.addEventListener("DOMContentLoaded", function () {
  document.querySelectorAll("[data-password-toggle]").forEach(function (button) {
    const input = button.parentElement.querySelector("input");
    if (!input) return;

    const label = button.dataset.passwordLabel || "password";
    button.addEventListener("click", function () {
      const showPassword = input.type === "password";
      input.type = showPassword ? "text" : "password";
      button.textContent = showPassword ? "Hide" : "Show";
      button.setAttribute("aria-label", (showPassword ? "Hide " : "Show ") + label);
      button.setAttribute("aria-pressed", String(showPassword));
    });
  });
});
