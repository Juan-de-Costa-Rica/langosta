// Moving through the answers: the "Next answer" button and keys, and the thread map on the right edge.

import { drawTo } from "./comments.js";
import { el } from "./dom.js";

/** The map is drawn after this pause: a long thread comes in many pieces. */
const MAP_MS = 200;

const answers = () => [...document.querySelectorAll(".cm.d0:not(.bot)")];
const toTop = (element) => element.scrollIntoView({ behavior: "smooth", block: "start" });

/** The place in `all` of the answer at the top of the screen, -1 above the first. */
function placeOnScreen(all, scroller) {
  const top = scroller.getBoundingClientRect().top + 60;
  return all.findLastIndex((answer) => answer.getBoundingClientRect().top <= top);
}

/** Keys n and p move between answers; x folds the current one and moves on. */
export function answerJumper(scroller) {
  let current = null;  // the answer jumped to, until the reader moves the page
  const placeOf = (all) => (all.includes(current) ? all.indexOf(current) : placeOnScreen(all, scroller));
  const go = (step) => {
    if (!answers().length) return;
    drawTo(() => answers()[Math.max(placeOf(answers()) + step, 0)], scroller);
    const all = answers();
    current = all[Math.min(Math.max(placeOf(all) + step, 0), all.length - 1)];
    all.forEach((x) => x.classList.remove("flash"));
    current.classList.add("flash");
    toTop(current);
  };
  const forget = (e) => { if (!["n", "p", "x"].includes(e.key) && !e.target.closest?.(".fab")) current = null; };
  for (const move of ["wheel", "touchmove", "pointerdown", "keydown"]) document.addEventListener(move, forget, { passive: true });
  document.body.append(el("button", { class: "fab", title: "Next answer (n)", "aria-label": "Next answer", onclick: () => go(1) }, el("i", {}, "↓"), el("span", {}, "Next answer")));
  document.addEventListener("keydown", (e) => {
    if (e.target.tagName === "INPUT" || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === "n") go(1);
    if (e.key === "p") go(-1);
    if (e.key === "x") {
      const all = answers();
      current = all[Math.max(placeOf(all), 0)];
      current?.classList.add("folded");
      go(1);
    }
  });
}

/** One bar per answer: height by its size, shade by its score, outlined when on screen. */
export function threadMap(scroller) {
  const strip = el("div", { class: "outline", title: "Thread map: one bar per answer" });
  document.body.append(strip);
  const mark = () => {
    const current = Math.max(placeOnScreen(answers(), scroller), 0);
    [...strip.children].forEach((bar, i) => bar.classList.toggle("on", i === current));
  };
  const draw = () => {
    if (getComputedStyle(strip).display === "none") return; // a phone has no map
    strip.style.setProperty("--bar", `${scroller.offsetWidth - scroller.clientWidth}px`); // the width of its scrollbar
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
  let waiting;
  const drawSoon = () => {
    clearTimeout(waiting);
    waiting = setTimeout(draw, MAP_MS);
  };
  new MutationObserver(drawSoon)
    .observe(scroller, { subtree: true, childList: true, attributes: true, attributeFilter: ["class"] });
  addEventListener("resize", drawSoon); // a turned tablet may get its map only now
  draw();
}

function mapBar(answer, share, shade) {
  return el("i", { style: `flex:${share};--o:${shade.toFixed(2)}`, class: answer.classList.contains("folded") ? "f" : "",
    title: answer.querySelector(".cm-head b")?.textContent || "", onclick: () => toTop(answer) });
}
