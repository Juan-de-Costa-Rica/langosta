// The Listen buttons: a bar under each article, a chip on the post card, and the mini-player.

import { el } from "./dom.js";
import { sign } from "./icons.js";
import { drawMini, nextRate, player, seek, showSpoken, stop, toggle, jump } from "./listen.js";

export function listenBar(postId, article) {
  player.articles.set(postId, article);
  const control = {
    pid: postId,
    play: el("button", { class: "tool ls-play", title: "Read the article aloud (key l)", onclick: () => toggle(postId) }, sign("play"), "Listen"),
    rate: el("button", { class: "tool ls-rate", title: "Speed", onclick: nextRate }, ""),
    note: el("span", { class: "ls-note muted" }, ""),
  };
  player.addControl(control);
  return el("div", { class: "ls" }, control.play, control.rate, control.note);
}

/** A small Listen button for the post card, so the article plays while the comments are read. */
export function listenChip(postId, article) {
  const play = el("button", { class: "pp-listen", title: "Read the article aloud (key l)", onclick: () => toggle(postId) }, sign("play"), "Listen");
  player.articles.set(postId, article);
  player.addControl({ pid: postId, play });
  return play;
}

/** A click on a paragraph while listening jumps there; links in it still work. */
export function listenClick(e) {
  const state = player.state;
  const paragraph = e.target.closest("p[data-i]");
  const article = e.target.closest(".ar[data-pid]");
  if (article && state && article.dataset.pid !== state.pid) return;
  if (!state || !paragraph || e.target.closest("a") || !["playing", "paused", "loading"].includes(state.name)) return;
  const i = state.pieces.findIndex((piece) => piece.p === Number(paragraph.dataset.i));
  if (i >= 0) jump(i);
}

/** The floating player at the bottom left, made once. */
export function miniPlayer() {
  const mini = {
    play: el("button", { class: "mp-play", "aria-label": "Play or pause", onclick: () => player.state && toggle(player.state.pid) }, sign("play")),
    title: el("span", { class: "mp-title" }, ""),
    fill: el("i", {}),
    left: el("span", { class: "mp-left" }, ""),
    rate: el("button", { class: "mp-btn", title: "Speed", onclick: nextRate }, ""),
  };
  const bar = el("span", { class: "mp-bar", title: "Click to jump", onclick: (e) => {
    const rect = bar.getBoundingClientRect();
    seek((e.clientX - rect.left) / rect.width);
  } }, mini.fill);
  mini.el = el("div", { class: "mini", hidden: "hidden", role: "region", "aria-label": "Article player" },
    mini.play,
    el("span", { class: "mp-mid" }, mini.title, bar),
    mini.left, mini.rate,
    el("button", { class: "mp-btn", title: "Show the paragraph being read", "aria-label": "Show the paragraph being read", onclick: showSpoken }, sign("find")),
    el("button", { class: "mp-btn", title: "Stop", "aria-label": "Stop", onclick: stop }, sign("close")));
  document.body.append(mini.el);
  document.addEventListener("scroll", drawMini, { capture: true, passive: true });
  return mini;
}
