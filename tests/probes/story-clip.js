// A story whose other post links Streamable: its button shows a video player, which pauses when it goes out of sight.

import { report, until } from "./common.js";

async function check() {
  await until(() => document.querySelector(".post-row .post-pill"));
  const paused = new Set();
  HTMLMediaElement.prototype.pause = function () { paused.add(this); };
  const pill = document.querySelectorAll(".post-row .post-pill")[1];
  if (!pill) return "no post row";
  if (!pill.textContent.includes("video")) return "pill says " + pill.textContent;
  pill.click();
  const video = await until(() => document.querySelector(".src-alt video"), 30);
  if (video) {
    document.querySelector('.modes [aria-label="Stacked"]').click();
    if (!paused.has(video)) return "it plays on after the pane closed";
    paused.clear();
    document.querySelector(".post-row .post-pill").click();
    return paused.has(video) ? "ok" : "it plays on behind another post";
  }
  const other = document.querySelector(".src > .src-alt");
  return "no player: " + (other ? other.textContent.trim().slice(0, 80) : "no source");
}

check().then(report, (error) => report(String(error)));
