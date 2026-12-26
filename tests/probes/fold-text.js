// A long text opens with "Read more", and folds again from the middle of it.

import { report, until } from "./common.js";

async function check() {
  const button = await until(() => document.querySelector(".pp .more"));
  const body = document.querySelector(".pp-body");
  const talk = document.querySelector(".talk");
  const short = body.offsetHeight;
  button.click();
  if (body.offsetHeight <= short) return "it does not open";
  talk.scrollTop = 700;
  const place = button.getBoundingClientRect();
  if (button.getAttribute("aria-label") !== "Fold" || button.textContent || place.bottom > innerHeight) return `${button.textContent} at ${place.bottom}`;
  button.click();
  const top = document.querySelector(".pp").getBoundingClientRect().top;
  return body.offsetHeight === short && top >= 0 && button.textContent.startsWith("Read more") ? "ok" : `folded: ${body.offsetHeight} of ${short}, card at ${top}`;
}

check().then(report, (error) => report(String(error)));
