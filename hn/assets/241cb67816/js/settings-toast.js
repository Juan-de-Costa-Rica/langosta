// The "Saved" toast on Settings.

import { el } from "./dom.js";
import { sign } from "./icons.js";
import { toast } from "./toast.js";

export function celebrate(word = "Saved") {
  toast([el("b", {}, sign("check")), word]);
  const mark = document.querySelector(".set-head .mast-mark");
  if (!mark) return;
  mark.classList.remove("wave");
  void mark.offsetWidth;  // restarts the animation
  mark.classList.add("wave");
}
