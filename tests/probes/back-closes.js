// On a phone Back closes the full-size picture, then the pane, and only then leaves the post.

import { report, until, wait } from "./common.js";

const isLarge = () => !!document.querySelector(".lb");
const isOpen = () => document.body.classList.contains("m-split");

async function check() {
  const card = await until(() => document.querySelector(".col-only"));
  const here = location.href;
  const states = [];
  const note = () => states.push(`${isOpen() ? "pane" : ""}${isLarge() ? "+picture" : ""}`);
  const back = async () => { history.back(); await wait(300); note(); };
  card.click();
  document.querySelector(".src .big-img").click();
  note();
  await back();
  document.querySelector(".src .big-img").click();
  document.querySelector(".lb button").click();
  await wait(300);
  note();
  await back();
  const want = "pane+picture,pane,pane,";
  return String(states) === want && location.href === here ? "ok" : `${states} at ${location.pathname}`;
}

check().then(report, (error) => report(String(error)));
