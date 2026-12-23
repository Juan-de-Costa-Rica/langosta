// A story page whose post has no source of its own: Side by side shows another post, not an empty pane.

import { report, until, wait } from "./common.js";

const SIDE = '.modes [aria-label="Side by side"]';

async function check() {
  await until(() => document.querySelector(SIDE));
  await wait(300);
  document.querySelector(SIDE).click();
  await wait(1200);
  const shown = [...document.querySelectorAll(".src .src-inner")].filter((e) => !e.hidden).map((e) => e.textContent.trim()).join("");
  const split = document.body.classList.contains("m-split");
  return split && shown ? "ok" : `empty pane (split ${split}, text ${shown.length})`;
}

check().then(report, (error) => report(String(error)));
