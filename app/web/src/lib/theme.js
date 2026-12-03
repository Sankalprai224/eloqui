export const THEMES = ["sage", "ocean", "sand", "lavender", "nord", "solarized", "gruvbox", "catppuccin", "rose pine", "everforest", "tokyo night", "white", "sepia", "black"];
export const MODES = ["system", "light", "dark"];
const system = window.matchMedia("(prefers-color-scheme: dark)");

function stored(name, allowed) {
  try {
    const value = localStorage.getItem(name);
    return allowed.includes(value) ? value : allowed[0];
  } catch {
    return allowed[0];
  }
}

/** #fff to #ffffff: the build shortens colours, Android needs them long. */
export const longHex = (colour) => colour.replace(/^#([0-9a-f])([0-9a-f])([0-9a-f])$/i, "#$1$1$2$2$3$3");

export const current = () => ({ theme: stored("theme", THEMES), mode: stored("mode", MODES) });

export const isDark = (mode) => mode === "dark" || (mode === "system" && system.matches);

export function apply({ theme, mode } = current()) {
  const root = document.documentElement;
  root.dataset.theme = theme;
  root.dataset.mode = isDark(mode) ? "dark" : "light";
  window.shell?.bars(longHex(getComputedStyle(root).getPropertyValue("--bg").trim()), !isDark(mode));
}

export function choose(settings) {
  try {
    localStorage.setItem("theme", settings.theme);
    localStorage.setItem("mode", settings.mode);
  } catch {
    /* the choice then lasts until the app closes */
  }
  apply(settings);
}

system.addEventListener("change", () => apply());
