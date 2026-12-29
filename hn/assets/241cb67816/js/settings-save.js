// Saves the changes on Settings, one at a time and without a reload. Numbers change in place, so fast clicks
// all count; after any other change the page is drawn anew from what the server has.

import { data } from "./dom.js";
import { getJson, post } from "./requests.js";
import { local } from "./storage.js";

let waiting = null;  // numbers changed while a save was on its way: they go out together
let sending = null;
let changing = null;  // the last change that draws the page anew
let isPressed = false;  // a mouse button or a finger is down
let tell = () => {};
let show = () => {};

/** A list open in another tab hears this, and shows the change. */
const tellTabs = () => local.setItem("settings-changed", Date.now());

/** What was clicked shows it at once; the page is drawn anew when that small movement is over. */
const MOVING_MS = 200;

/** `draw(fresh, word, focused)` draws the page anew, says `word` and gives the focus back. */
export function drawWith(draw) {
  show = draw;
}

/** Draw the page from what the server has now. */
export async function refresh(word, focused) {
  const fresh = await getJson("/hn/settings.json");
  if (fresh) show(fresh, word, focused);
  else location.reload();
}

/**
 * Do `request` once the numbers are saved, then draw the page anew and say `word`, which may be a function of the
 * answer. Until then the page takes no clicks: they would work on what is old. Returns the answer, which can hold an `error`.
 */
export async function change(request, word) {
  const page = document.querySelector("main");
  if (page.inert) return {};  // the second of two fast presses
  changing = changeNow(page, request, word);
  return changing;
}

async function changeNow(page, request, word) {
  const focused = document.activeElement;
  page.inert = true;
  const moved = new Promise((resolve) => { setTimeout(resolve, MOVING_MS); });
  await sending;
  let answer = waiting ? await post("/hn/settings", waiting) : {};
  if (!answer.error) {
    waiting = null;
    answer = await request();
  }
  if (!answer.error) {
    tellTabs();
    await moved;
    await refresh(typeof word === "function" ? word(answer) : word, focused);
  }
  page.inert = false;
  if (answer.error) focused?.focus({ preventScroll: true });
  return answer;
}

/** Save some settings; whether that worked. */
export async function save(part) {
  const answer = await change(() => post("/hn/settings", part), "Saved");
  if (answer.error) setTimeout(() => alert(answer.error), 50);  // once the choice went back
  return !answer.error;
}

/**
 * Do `save` for a field that lost the focus. When a press took it, the click of that press comes first, for the page
 * takes none while it saves; a link waits until it is saved.
 */
export function saveAfterClick(save) {
  if (!isPressed) return save();
  let next = "";
  const hold = (event) => {
    const link = event.target.closest?.("a[href]");
    if (!link || link.target || event.ctrlKey || event.metaKey || event.shiftKey) return;
    event.preventDefault();
    next = link.href;
  };
  addEventListener("click", hold, true);
  addEventListener("mouseup", () => setTimeout(async () => {
    removeEventListener("click", hold, true);
    await changing;
    await save();
    if (next) location.href = next;
  }), { once: true });
}

addEventListener("mousedown", () => { isPressed = true; }, true);
addEventListener("mouseup", () => { isPressed = false; }, true);

/** Save a number, or the order of the topics, in place. Once nothing waits, the last `saved` is called, with the new counts in `data`. */
export function saveNumber(part, saved) {
  tell = saved;
  waiting = { ...waiting, ...part };
  sending ||= sendNumbers().finally(() => { sending = null; });
}

async function sendNumbers() {
  while (waiting) {
    const part = waiting;
    waiting = null;
    const answer = await post("/hn/settings", part);
    if (answer.unreachable) waiting = { ...part, ...waiting };  // the next change tries again
    if (answer.error) {
      alert(answer.error);
      if (answer.unreachable) return;
      waiting = null;
      return refresh();  // back to the numbers the server has
    }
    if (waiting) continue;
    tellTabs();
    Object.assign(data, { places: answer.places, sizes: answer.sizes });
    tell();
  }
}

/** For a link to the list: it waits for a save on its way, or the list would come without it. */
export async function leaveSaved(event) {
  if (!sending || event.ctrlKey || event.metaKey || event.shiftKey) return;
  event.preventDefault();
  const { href } = event.currentTarget;
  await sending;
  location.href = href;
}

/** The counts after a sub went on or off, in `data`. */
export async function renewCounts() {
  tellTabs();
  await sending;
  const fresh = await getJson("/hn/settings.json");
  if (fresh) Object.assign(data, { places: fresh.places, sizes: fresh.sizes });
}

// Leaving right after a click must not lose it.
addEventListener("pagehide", () => {
  if (!waiting) return;
  navigator.sendBeacon("/hn/settings", new Blob([JSON.stringify(waiting)], { type: "application/json" }));
  waiting = null;
  tellTabs();
});
