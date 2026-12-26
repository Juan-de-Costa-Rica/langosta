// The "Saved" toast on Settings.

import { el } from "./dom.js";
import { sign } from "./icons.js";

export function celebrate(word = "Saved") {
  document.querySelector(".set-toast")?.remove();
  const toast = el("div", { class: "set-toast", role: "status" }, el("b", {}, sign("check")), word);
  document.body.append(toast);
  setTimeout(() => toast.classList.add("gone"), 1800);
  setTimeout(() => toast.remove(), 2300);
  const mark = document.querySelector(".set-head .mast-mark");
  if (!mark) return;
  mark.classList.remove("wave");
  void mark.offsetWidth;  // restarts the animation
  mark.classList.add("wave");
}
