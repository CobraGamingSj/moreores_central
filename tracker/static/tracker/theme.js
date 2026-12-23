(function () {
  const root = document.documentElement;
  const trigger = document.getElementById("theme-menu-trigger");
  const menu = document.getElementById("theme-menu");

  if (!trigger || !menu) return;

  const choices = Array.from(menu.querySelectorAll("[data-theme-choice]"));
  const systemPreference = window.matchMedia("(prefers-color-scheme: dark)");
  const themes = {
    purple: { mode: "dark", palette: "purple", inverted: "false" },
    light: { mode: "light", palette: "purple", inverted: "false" },
    dark: { mode: "dark", palette: "neutral", inverted: "false" },
    "light-inverted": { mode: "light", palette: "purple", inverted: "true" },
    red: { mode: "dark", palette: "red", inverted: "false" },
    blue: { mode: "dark", palette: "blue", inverted: "false" }
  };

  function applyTheme(name, persist) {
    const choice = name === "system"
      ? (systemPreference.matches
          ? { mode: "dark", palette: "purple", inverted: "false" }
          : { mode: "light", palette: "purple", inverted: "false" })
      : themes[name] || themes.purple;

    root.dataset.theme = choice.mode;
    root.dataset.palette = choice.palette;
    root.dataset.inverted = choice.inverted;
    const selectedName = (themes[name] || name === "system") ? name : "purple";
    root.dataset.selectedTheme = selectedName;

    choices.forEach(function (button) {
      const selected = button.dataset.themeChoice === selectedName;
      button.setAttribute("aria-checked", String(selected));
      button.classList.toggle("is-selected", selected);
    });

    if (persist) {
      try {
        localStorage.setItem("moreores-theme-choice", root.dataset.selectedTheme);
      } catch (error) {
        // The theme remains active until the page closes when storage is unavailable.
      }
    }
  }

  function closeMenu(restoreFocus) {
    menu.hidden = true;
    trigger.setAttribute("aria-expanded", "false");
    if (restoreFocus) trigger.focus();
  }

  trigger.addEventListener("click", function () {
    const willOpen = menu.hidden;
    menu.hidden = !willOpen;
    trigger.setAttribute("aria-expanded", String(willOpen));

    if (willOpen) {
      const selected = menu.querySelector('[aria-checked="true"]') || choices[0];
      selected.focus();
    }
  });

  choices.forEach(function (button) {
    button.addEventListener("click", function () {
      applyTheme(button.dataset.themeChoice, true);
      closeMenu(true);
    });

    button.addEventListener("keydown", function (event) {
      const currentIndex = choices.indexOf(button);
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        const step = event.key === "ArrowDown" ? 1 : -1;
        choices[(currentIndex + step + choices.length) % choices.length].focus();
      }
    });
  });

  document.addEventListener("pointerdown", function (event) {
    if (!event.target.closest(".theme-picker")) closeMenu(false);
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && !menu.hidden) closeMenu(true);
  });

  systemPreference.addEventListener("change", function () {
    if (root.dataset.selectedTheme === "system") applyTheme("system", false);
  });

  applyTheme(root.dataset.selectedTheme || "purple", false);
})();
