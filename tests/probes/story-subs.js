// A story page opens with both subs mixed; taking one out keeps the row of subs in place.

import { appModule, report, until, wait } from "./common.js";

async function check() {
  const { scrollerOf } = await appModule("./dom.js");
  const row = await until(() => document.querySelector(".mix-subs"));
  if (!row) return "no row";
  if (row.querySelector(".mix-all")) return "All shown with two subs";
  await wait(1500);
  if (!document.querySelector(".cm.has-sub")) return "not mixed on open";
  scrollerOf(row).scrollBy(0, row.getBoundingClientRect().top - 200);
  await wait(200);
  const before = row.getBoundingClientRect().top;
  document.querySelectorAll(".mix-subs .mix-sub")[1].click();
  await wait(1500);
  const moved = Math.round(row.getBoundingClientRect().top - before);
  if (document.querySelectorAll(".cm.has-sub").length) return "the click did not take a sub out";
  const pill = document.querySelector(".post-row .post-pill:nth-of-type(2)");
  if (!pill) return "no post row";
  pill.click();
  await wait(800);
  const other = document.querySelector(".src > .src-alt");
  if (!other || other.hidden || !other.textContent.includes("Can't show it here")) return "source switch showed nothing";
  return Math.abs(moved) < 2 ? "ok" : `moved ${moved}`;
}

check().then(report, (error) => report(String(error)));
