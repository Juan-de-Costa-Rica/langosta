// Stacked story page: the column keeps its width whichever post is picked. Set layout "stack" first.

import { report, until, wait } from "./common.js";

async function check() {
  await until(() => document.querySelector(".post-row .post-pill"));
  await wait(1200);
  const width = () => Math.round(document.querySelector(".talk-inner").getBoundingClientRect().width);
  const pills = document.querySelectorAll(".post-row .post-pill");
  if (pills.length < 2) return "no post row";
  const seen = [width()];
  for (const pill of [pills[1], pills[0]]) {
    pill.click();
    await wait(800);
    seen.push(width());
  }
  return seen.every((w) => w === seen[0]) ? "ok" : "widths " + seen.join(", ");
}

check().then(report, (error) => report(String(error)));
