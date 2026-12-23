// The "Saved" toast on Settings, also after a change that reloads the page.

import { el } from "./dom.js";
import { session } from "./storage.js";

export function celebrate(word = "Saved") {
  document.querySelector(".set-toast")?.remove();
  const toast = el("div", { class: "set-toast", role: "status" }, el("b", {}, "✓"), word);
  document.body.append(toast);
  setTimeout(() => toast.classList.add("gone"), 1800);
  setTimeout(() => toast.remove(), 2300);
  const mark = document.querySelector(".set-head .mast-mark");
  if (!mark) return;
  mark.classList.remove("wave");
  void mark.offsetWidth;  // restarts the animation
  mark.classList.add("wave");
}

export function savedReload(word) {
  session.setItem("saved", word);
  location.reload();
}

export function celebratePending() {
  const word = session.getItem("saved");
  if (!word) return;
  session.removeItem("saved");
  setTimeout(() => celebrate(word), 150);
}
