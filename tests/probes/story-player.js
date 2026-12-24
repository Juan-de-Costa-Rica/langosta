// A story with an outside video and an article: the player shows while its source is picked, and waits out of sight while another one is.
import { report, until, wait } from "./common.js";

const seen = () => [...document.querySelectorAll(".embed-box")].some((box) => box.offsetParent);
const pill = (isVideo) => [...document.querySelectorAll(".post-row button")].find((button) => /video/.test(button.textContent) === isVideo);
const said = [];

async function check() {
  if (!await until(() => pill(true) && pill(false))) return "no two sources";
  if (!document.querySelector(".embed-play")?.offsetParent) pill(true).click();
  const play = await until(() => [...document.querySelectorAll(".embed-play")].find((button) => button.offsetParent));
  if (!play) return "no card to play";
  play.click();
  await wait(200);
  if (!seen()) said.push("the player does not show");
  pill(false).click();
  await wait(400);
  if (seen()) said.push("the player stays over the other source");
  pill(true).click();
  await wait(400);
  if (!seen() && ![...document.querySelectorAll(".embed-play")].some((button) => button.offsetParent)) said.push("the video does not come back");
  return said.join("; ") || "ok";
}

check().then(report, (error) => report(String(error)));
