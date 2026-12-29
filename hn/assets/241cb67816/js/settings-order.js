// The grip of a topic on Settings: drag it, or press the arrow keys on it, to change the order of the topics.

import { el } from "./dom.js";

const EDGE = 90; // px from the top or bottom of the window where a drag scrolls the page
const SCROLL = 9; // px a frame
const STILL = 4; // px a press may shake before it is a drag

const isCard = (element) => (element?.matches(".set-topic") ? element : null);
const above = (card) => isCard(card.previousElementSibling);
const below = (card) => isCard(card.nextElementSibling);
const placeOf = (card) => [...card.parentElement.children].filter(isCard).indexOf(card);
const middle = (card) => card.offsetTop + card.offsetHeight / 2;

/** `card` trades places with its neighbor. The neighbor is the one that moves, so `card` keeps the pointer and the focus. */
function trade(card, neighbor) {
  const from = neighbor.offsetTop;
  if (neighbor === below(card)) card.before(neighbor);
  else card.after(neighbor);
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  neighbor.animate([{ translate: `0 ${from - neighbor.offsetTop}px` }, { translate: "0 0" }], 150);
}

/** `moved` gets the topic's new place, from 0, once it is let go somewhere else. */
export function topicGrip(name, moved) {
  const button = el("button", { class: "topic-grip", "aria-label": `Move ${name}`, title: "Drag to change the order. The arrow keys work too.",
    onpointerdown: drag, onkeydown: step });

  function step(event) {
    if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;
    event.preventDefault();
    const card = button.closest(".set-topic");
    const neighbor = event.key === "ArrowUp" ? above(card) : below(card);
    if (!neighbor || card.classList.contains("dragged")) return;
    trade(card, neighbor);
    card.scrollIntoView({ block: "nearest" });
    moved(placeOf(card));
  }

  function drag(event) {
    const card = button.closest(".set-topic");
    // With a name being typed, the press ends that: it saves, and the page is drawn anew.
    if (event.button || card.classList.contains("dragged") || document.querySelector(".topic-rename")) return;
    const start = placeOf(card);
    const grabbed = event.clientY + scrollY - card.offsetTop;
    const listening = new AbortController();
    let pointer = event.clientY;
    let isMoving = false;

    const follow = () => {
      let top = pointer + scrollY - grabbed;
      while (below(card) && top + card.offsetHeight > middle(below(card))) trade(card, below(card));
      while (above(card) && top < middle(above(card))) trade(card, above(card));
      if (!above(card)) top = Math.max(top, card.offsetTop);
      if (!below(card)) top = Math.min(top, card.offsetTop);
      card.style.translate = `0 ${top - card.offsetTop}px`;
    };
    const scroll = () => {
      if (!card.isConnected) listening.abort(); // the page was drawn anew
      if (listening.signal.aborted) return;
      const way = pointer < EDGE ? -1 : pointer > innerHeight - EDGE ? 1 : 0;
      const canMove = way < 0 ? above(card) : below(card);
      if (isMoving && way && canMove) {
        scrollBy({ top: way * SCROLL, behavior: "instant" });
        follow();
      }
      requestAnimationFrame(scroll);
    };
    const letGo = () => {
      listening.abort();
      card.classList.remove("dragged");
      card.style.translate = "";
      if (placeOf(card) !== start) moved(placeOf(card));
    };
    const cancel = () => {
      while (placeOf(card) > start) trade(card, above(card));
      while (placeOf(card) < start) trade(card, below(card));
      letGo();
    };

    const on = (target, type, act) => target.addEventListener(type, act, { signal: listening.signal });
    on(button, "pointermove", (move) => {
      isMoving ||= Math.abs(move.clientY - event.clientY) > STILL;
      pointer = move.clientY;
      if (isMoving) follow();
    });
    on(button, "pointerup", letGo);
    on(button, "lostpointercapture", letGo);
    on(button, "pointercancel", cancel);
    on(document, "keydown", (key) => { if (key.key === "Escape") cancel(); });
    button.setPointerCapture(event.pointerId);
    card.classList.add("dragged");
    requestAnimationFrame(scroll);
  }

  return button;
}
