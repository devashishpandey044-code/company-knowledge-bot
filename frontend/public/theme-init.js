// Apply the saved theme before the page paints, so there is no light/dark flash.
// A separate file (not inline in index.html) so the Content-Security-Policy can block
// every inline script.
try {
  const saved = localStorage.getItem("kb-theme");
  const dark =
    saved === "dark" ||
    (saved !== "light" && window.matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.classList.toggle("dark", dark);
} catch {
  // Storage blocked (for example strict privacy mode): keep the default theme
}
