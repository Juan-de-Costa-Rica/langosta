// The full-size picture takes the focus and gives it back. A click beside the picture closes it, one on it does not.

import { report, until, wait } from "./common.js";

const view = () => document.querySelector(".lb");

async function check() {
  const picture = await until(() => document.querySelector(".inline-src .big-img"));
  if (!picture) return "no picture";
  picture.focus();
  picture.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
  if (!view()) return "Enter does not open it";
  if (!view().contains(document.activeElement)) return "the focus stays behind it";
  if (!document.querySelector(".bar").inert) return "the page behind takes keys";
  view().querySelector("img").click();
  if (!view()) return "a click on the picture closed it";
  view().querySelector(".lb-stage").click();
  await wait(300);
  if (view()) return "a click beside the picture does not close it";
  return document.activeElement === picture && !document.querySelector(".bar").inert ? "ok" : `the focus is on ${document.activeElement.tagName}.${document.activeElement.className}, bar inert ${document.querySelector(".bar").inert}`;
}

check().then(report, (error) => report(String(error)));
