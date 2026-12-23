// The layout switch: two buttons, the keys, and a choice that is kept.

import { report, until, wait } from "./common.js";

const layout = () => ["m-split", "m-stack", "m-col"].filter((name) => document.body.classList.contains(name)).join("+");
const press = (key) => document.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
// The width that was set: the animation toward it can stall on the simulated clock.
const sourceWidth = () => Math.round(100 * parseFloat(document.querySelector(".flow").style.gridTemplateColumns));

async function check() {
  await until(() => document.querySelector(".modes button"));
  await wait(500);
  const labels = [...document.querySelectorAll(".modes button")].map((button) => button.getAttribute("aria-label")).join(", ");
  if (labels !== "Side by side, Stacked") return `buttons: ${labels}`;
  if (layout() !== "m-split") return `opens as ${layout()}`;
  document.querySelector('[aria-label="Stacked"]').click();
  if (layout() !== "m-stack+m-col" || localStorage.getItem("layout") !== "stack") return `stacked gives ${layout()}`;
  press("s");
  if (layout() !== "m-split" || localStorage.getItem("layout") !== "split") return `key s gives ${layout()}`;
  press("[");
  if (sourceWidth() !== 68) return `wider gives ${sourceWidth()}`;
  press("]");
  press("]");
  press("]");
  if (sourceWidth() !== 32) return `narrower gives ${sourceWidth()}`;
  document.dispatchEvent(new KeyboardEvent("keydown", { key: "s", ctrlKey: true, bubbles: true }));
  press("Escape");
  press("a");
  return layout() === "m-split" ? "ok" : `an old key gives ${layout()}`;
}

check().then(report, (error) => report(String(error)));
