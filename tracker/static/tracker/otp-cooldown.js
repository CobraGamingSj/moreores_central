document.addEventListener("DOMContentLoaded", function () {
  document.querySelectorAll("[data-otp-resend]").forEach(function (button) {
    const output = button.parentElement.querySelector("[data-otp-countdown]");
    const originalLabel = button.textContent.trim();
    let remaining = Math.max(0, Number.parseInt(button.dataset.cooldown || "0", 10));

    function update() {
      button.disabled = remaining > 0;
      button.textContent = remaining > 0 ? "Resend code in " + remaining + "s" : originalLabel;
      if (output) {
        output.textContent = remaining > 0
          ? "You can request another code when the timer ends."
          : "You can request another code now.";
      }
      if (remaining > 0) {
        remaining -= 1;
        window.setTimeout(update, 1000);
      }
    }

    update();
  });
});
