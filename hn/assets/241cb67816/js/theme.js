// Applies the saved theme before first paint. A classic script, loaded first in the page head.
function applyTheme() {
  try {
    const theme = localStorage.getItem("theme");
    if (theme) document.documentElement.dataset.theme = theme;
    else delete document.documentElement.dataset.theme;
  } catch {
    // Storage can be blocked; the system theme applies.
  }
}
applyTheme();
addEventListener("pageshow", applyTheme);  // a page the browser kept may have an older theme
