// Moving through the answers: the "Next answer" button and keys, and the thread map on the right edge.

import { el } from "./dom.js";

const answers = () => [...document.querySelectorAll(".cm.d0:not(.bot)")];
const toTop = (element) => element.scrollIntoView({ behavior: "smooth", block: "start" });

/** Keys n and p move between answers; x folds the current one and moves on. */
export function answerJumper() {
  let current = -1;
  const go = (step) => {
    const all = answers();
    if (!all.length) return;
    current = Math.min(Math.max(current + step, 0), all.length - 1);
    all.forEach((x) => x.classList.remove("flash"));
    all[current].classList.add("flash");
    toTop(all[current]);
  };
  document.body.append(el("button", { class: "fab", title: "Next answer (n)", onclick: () => go(1) }, "↓ Next answer"));
  document.addEventListener("keydown", (e) => {
    if (e.target.tagName === "INPUT" || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === "n") go(1);
    if (e.key === "p") go(-1);
    if (e.key === "x") {
      const all = answers();
      if (current < 0) current = 0;
      if (all[current]) all[current].classList.add("folded");
      go(1);
    }
  });
}

/** One bar per answer: height by its size, shade by its score, outlined when on screen. */
export function threadMap(scroller) {
  const strip = el("div", { class: "outline", title: "Thread map: one bar per answer" });
  document.body.append(strip);
  const mark = () => {
    const top = scroller.getBoundingClientRect().top + 60;
    let current = 0;
    answers().forEach((answer, i) => { if (answer.getBoundingClientRect().top <= top) current = i; });
    [...strip.children].forEach((bar, i) => bar.classList.toggle("on", i === current));
  };
  const draw = () => {
    const all = answers();
    const sizes = all.map((answer) => Math.max(1, answer.textContent.length));
    const total = sizes.reduce((a, b) => a + b, 0);
    const max = Math.max(...all.map((answer) => Number(answer.dataset.score) || 0), 1);
    const shade = (answer) => 0.25 + 0.75 * Math.sqrt((Number(answer.dataset.score) || 0) / max);
    strip.replaceChildren(...all.map((answer, i) => mapBar(answer, sizes[i] / total, shade(answer))));
    mark();
  };
  scroller.addEventListener("scroll", mark, { passive: true });
  // Redraw when answers fold, sort or filter.
  new MutationObserver(() => requestAnimationFrame(draw))
    .observe(scroller, { subtree: true, childList: true, attributes: true, attributeFilter: ["class"] });
  draw();
}

function mapBar(answer, share, shade) {
  // In a story's mix a bar takes its sub's color, never paler than half, so subs stay apart.
  const color = answer.style.getPropertyValue("--sc");
  const look = color ? `--bc:${color};--o:${Math.max(0.5, shade).toFixed(2)}` : `--o:${shade.toFixed(2)}`;
  return el("i", { style: `flex:${share};${look}`, class: answer.classList.contains("folded") ? "f" : "",
    title: answer.querySelector(".cm-head b")?.textContent || "", onclick: () => toTop(answer) });
}
