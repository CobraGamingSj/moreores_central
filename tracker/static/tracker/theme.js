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
    blue: { mode: "dark", palette: "blue", inverted: "false" },
    yellow: { mode: "dark", palette: "yellow", inverted: "false" },
    green: { mode: "dark", palette: "green", inverted: "false" },
    orange: { mode: "dark", palette: "orange", inverted: "false" },
    white: { mode: "light", palette: "white", inverted: "false" },
    black: { mode: "dark", palette: "black", inverted: "false" },
    "minecraft-purple": { mode: "dark", palette: "purple", inverted: "false", font: "minecraft" },
    "minecraft-light": { mode: "light", palette: "purple", inverted: "false", font: "minecraft" },
    "minecraft-dark": { mode: "dark", palette: "neutral", inverted: "false", font: "minecraft" },
    "minecraft-light-inverted": { mode: "light", palette: "purple", inverted: "true", font: "minecraft" },
    "minecraft-red": { mode: "dark", palette: "red", inverted: "false", font: "minecraft" },
    "minecraft-blue": { mode: "dark", palette: "blue", inverted: "false", font: "minecraft" },
    "minecraft-yellow": { mode: "dark", palette: "yellow", inverted: "false", font: "minecraft" },
    "minecraft-green": { mode: "dark", palette: "green", inverted: "false", font: "minecraft" },
    "minecraft-orange": { mode: "dark", palette: "orange", inverted: "false", font: "minecraft" },
    "minecraft-white": { mode: "light", palette: "white", inverted: "false", font: "minecraft" },
    "minecraft-black": { mode: "dark", palette: "black", inverted: "false", font: "minecraft" }
  };

  function resolveTheme(name) {
    if (name === "system" || name === "minecraft-system") {
      const font = name === "minecraft-system" ? "minecraft" : "default";
      return systemPreference.matches
        ? { mode: "dark", palette: "neutral", inverted: "false", font }
        : { mode: "light", palette: "purple", inverted: "false", font };
    }

    return themes[name] || themes.purple;
  }

  function applyTheme(name, persist) {
    const selectedName = name === "system" || name === "minecraft-system" || themes[name] ? name : "purple";
    const theme = resolveTheme(selectedName);

    root.dataset.theme = theme.mode;
    root.dataset.palette = theme.palette;
    root.dataset.inverted = theme.inverted;
    root.dataset.font = theme.font || "default";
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
    if (root.dataset.selectedTheme === "system" || root.dataset.selectedTheme === "minecraft-system") {
      applyTheme(root.dataset.selectedTheme, false);
    }
  });

  applyTheme(root.dataset.selectedTheme || "purple", false);
})();
