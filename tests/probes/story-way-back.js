// On a phone every source of a story covers the comments, and has a button that leads back to them.

import { report, until, wait } from "./common.js";

const isOpen = () => document.body.classList.contains("m-split");

async function check() {
  const pill = await until(() => document.querySelector(".post-row .post-pill:nth-of-type(2)"));
  if (!pill) return "no second source";
  pill.click();
  await until(isOpen);
  let button, cover;
  const isFree = () => {
    button = [...document.querySelectorAll(".src .src-head button")].find((one) => one.offsetParent);
    if (!button) return false;
    const place = button.getBoundingClientRect();
    cover = document.elementFromPoint(place.left + place.width / 2, place.top + place.height / 2);
    return button.contains(cover);
  };
  if (!await until(isFree)) return button ? `the way back is covered by ${cover ? `${cover.tagName}.${cover.className}` : "nothing on screen"}` : "no way back";
  button.click();
  await wait(300);
  return isOpen() ? "it stays open" : "ok";
}

check().then(report, (error) => report(String(error)));
