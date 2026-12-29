// A short word at the bottom of the page, gone after a moment.

import { el } from "./dom.js";

export function toast(content, ms = 1800) {
  document.querySelector(".set-toast")?.remove();
  const element = el("div", { class: "set-toast", role: "status" }, content);
  document.body.append(element);
  setTimeout(() => element.classList.add("gone"), ms);
  setTimeout(() => element.remove(), ms + 500);
}
