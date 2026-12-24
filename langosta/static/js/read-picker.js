// What a post does once it is read: four tiles, each acted out by a lobster on a tiny list.

import { el } from "./dom.js";
import { livelyLobster, tinyPicture } from "./icons.js";
import { tileBox, tiles } from "./settings-controls.js";

// From the least change to the most.
const STYLES = [
  ["same", "Leave it", "It looks just the same."],
  ["gray", "Fade it", "Still there, just quieter."],
  ["thin", "Shrink it", "One thin line, where it was."],
  ["sink", "Sink it", "Tucked away at the end."],
];

/** The tiles, `now` picked. The picked one plays twice, any under the pointer plays on; at rest each shows how it ends. */
export function readPicker(now, on) {
  const pick = (key) => (key === now ? true : on(key));
  const box = tileBox("read-picker", "When you read a post");
  box.append(...tiles(STYLES.map(([key, title, help]) => ({ key, title, help, sketch: stage(key) })), now, pick));
  return box;
}

function stage(key) {
  const row = (name) => el("i", { class: `rd-row rd-${name}` }, el("i", { class: "rd-title" }), el("i", { class: "rd-facts" }), tinyPicture());
  return el("div", { class: `tp-page rd-page rd-${key}`, "aria-hidden": "true" }, ...["one", "two", "three", "four"].map(row),
    el("i", { class: "rd-fold" }), el("i", { class: "rd-lobster" }, livelyLobster()));
}
