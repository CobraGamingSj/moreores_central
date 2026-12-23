(function () {
  const root = document.documentElement;
  const selector = document.getElementById("theme-selector");

  if (!selector) return;

  const systemPreference = window.matchMedia("(prefers-color-scheme: dark)");
  const themes = {
    purple: { mode: "dark", palette: "purple", inverted: "false" },
    light: { mode: "light", palette: "purple", inverted: "false" },
    dark: { mode: "dark", palette: "neutral", inverted: "false" },
    "light-inverted": { mode: "light", palette: "purple", inverted: "true" },
    red: { mode: "dark", palette: "red", inverted: "false" },
    blue: { mode: "dark", palette: "blue", inverted: "false" }
  };

  function resolveTheme(name) {
    if (name === "system") {
      return systemPreference.matches
        ? { mode: "dark", palette: "neutral", inverted: "false" }
        : { mode: "light", palette: "purple", inverted: "false" };
    }

    return themes[name] || themes.purple;
  }

  function applyTheme(name, persist) {
    const selectedName = name === "system" || themes[name] ? name : "purple";
    const theme = resolveTheme(selectedName);

    root.dataset.theme = theme.mode;
    root.dataset.palette = theme.palette;
    root.dataset.inverted = theme.inverted;
    root.dataset.selectedTheme = selectedName;
    selector.value = selectedName;

    if (persist) {
      try {
        localStorage.setItem("moreores-theme-choice", selectedName);
      } catch (error) {
        // The theme remains active for this page when storage is unavailable.
      }
    }
  }

  selector.addEventListener("change", function () {
    applyTheme(selector.value, true);
  });

  systemPreference.addEventListener("change", function () {
    if (root.dataset.selectedTheme === "system") applyTheme("system", false);
  });

  applyTheme(root.dataset.selectedTheme || "purple", false);
})();
