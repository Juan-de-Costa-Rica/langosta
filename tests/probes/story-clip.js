// A story whose other post links Streamable: its button shows a video player.

import { report, until } from "./common.js";

async function check() {
  await until(() => document.querySelector(".post-row .post-pill"));
  const pill = document.querySelectorAll(".post-row .post-pill")[1];
  if (!pill) return "no post row";
  if (!pill.textContent.includes("video")) return "pill says " + pill.textContent;
  pill.click();
  if (await until(() => document.querySelector(".src-alt video"), 30)) return "ok";
  const other = document.querySelector(".src > .src-alt");
  return "no player: " + (other ? other.textContent.trim().slice(0, 80) : "no source");
}

check().then(report, (error) => report(String(error)));
