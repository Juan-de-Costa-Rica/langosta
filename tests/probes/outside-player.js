// A YouTube post (youtu.be/h77baf0FXPA?t=1m5s): a card first, the player only after Play.

import { report, until, wait } from "./common.js";

const WANT = "https://www.youtube-nocookie.com/embed/h77baf0FXPA?autoplay=1&rel=0&playsinline=1&start=65";

async function check() {
  const play = await until(() => document.querySelector(".embed-card .embed-play"));
  if (!play) return "no card: " + (document.querySelector(".src-fail")?.textContent || "none").slice(0, 80);
  if (document.querySelector("iframe")) return "player before the click";
  play.click();
  await wait(200);
  const frame = document.querySelector(".embed-box iframe");
  return frame && frame.src === WANT && !document.querySelector(".embed-card") ? "ok" : "player " + (frame ? frame.src : "missing");
}

check().then(report, (error) => report(String(error)));
