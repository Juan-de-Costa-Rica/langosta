// Saves the changes on Settings, one at a time and without a reload. Numbers change in place, so fast clicks
// all count; after any other change the page is drawn anew from what the server has.

import { data } from "./dom.js";
import { getJson, post } from "./requests.js";

let waiting = null;  // numbers changed while a save was on its way: they go out together
let sending = null;
let show = () => {};

/** `draw(fresh, word, focused)` draws the page anew, says `word` and gives the focus back. */
export function drawWith(draw) {
  show = draw;
}

/** Draw the page from what the server has now. */
export async function refresh(word, focused) {
  const fresh = await getJson("/settings.json");
  if (fresh) show(fresh, word, focused);
  else location.reload();
}

/**
 * Do `request` once the numbers are saved, then draw the page anew and say `word`, which may be a function of the
 * answer. Until then the page takes no clicks: they would work on what is old. Returns the answer, which can hold an `error`.
 */
export async function change(request, word) {
  const page = document.querySelector("main");
  const focused = document.activeElement;
  page.inert = true;
  await sending;
  let answer = waiting ? await post("/settings", waiting) : {};
  if (!answer.error) {
    waiting = null;
    answer = await request();
  }
  if (!answer.error) await refresh(typeof word === "function" ? word(answer) : word, focused);
  page.inert = false;
  if (answer.error) focused?.focus({ preventScroll: true });
  return answer;
}

/** Save some settings. */
export async function save(part) {
  const answer = await change(() => post("/settings", part), "Saved");
  if (answer.error) alert(answer.error);
}

/** Save a number in place. `saved` is called once nothing waits, with the new counts in `data`. */
export function saveNumber(part, saved) {
  waiting = { ...waiting, ...part };
  sending ||= sendNumbers(saved).finally(() => { sending = null; });
}

async function sendNumbers(saved) {
  while (waiting) {
    const part = waiting;
    waiting = null;
    const answer = await post("/settings", part);
    if (answer.unreachable) waiting = { ...part, ...waiting };  // the next change tries again
    if (answer.error) {
      alert(answer.error);
      if (answer.unreachable) return;
      waiting = null;
      return refresh();  // back to the numbers the server has
    }
    if (waiting) continue;
    Object.assign(data, { places: answer.places, sizes: answer.sizes });
    saved();
  }
}

/** The counts after a sub went on or off, in `data`. */
export async function renewCounts() {
  await sending;
  const fresh = await getJson("/settings.json");
  if (fresh) Object.assign(data, { places: fresh.places, sizes: fresh.sizes });
}

// Leaving right after a click must not lose it.
addEventListener("pagehide", () => {
  if (waiting) navigator.sendBeacon("/settings", new Blob([JSON.stringify(waiting)], { type: "application/json" }));
  waiting = null;
});
