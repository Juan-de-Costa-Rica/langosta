// Saves the changes on Settings one at a time. Numbers save in place, so fast clicks all count; the rest shows the page anew.

import { data } from "./dom.js";
import { post } from "./requests.js";
import { savedReload } from "./settings-toast.js";

let waiting = null;  // numbers changed while a save was on its way: they go out together
let sending = null;

/** Save `change` and show the page anew. Until then nothing on the page takes a click, which would work on what is old. */
export async function save(change) {
  const page = document.querySelector("main");
  page.inert = true;
  await sending;
  const answer = await post("/settings", { ...waiting, ...change });
  if (!answer.error) {
    waiting = null;
    return savedReload("Saved");
  }
  page.inert = false;
  alert(answer.error);
}

/** Save a number without a reload. `saved` is called once nothing waits, with the new counts in `data`. */
export function saveInPlace(change, saved) {
  waiting = { ...waiting, ...change };
  sending ||= sendNumbers(saved).finally(() => { sending = null; });
}

async function sendNumbers(saved) {
  while (waiting) {
    const change = waiting;
    waiting = null;
    const answer = await post("/settings", change);
    if (answer.unreachable) waiting = { ...change, ...waiting };  // the next change tries again
    if (answer.error) {
      alert(answer.error);
      if (!answer.unreachable) location.reload();  // back to the numbers the server has
      return;
    }
    if (waiting) continue;
    Object.assign(data, { places: answer.places, sizes: answer.sizes });
    saved();
  }
}

// Leaving right after a click must not lose it.
addEventListener("pagehide", () => {
  if (waiting) navigator.sendBeacon("/settings", new Blob([JSON.stringify(waiting)], { type: "application/json" }));
  waiting = null;
});
