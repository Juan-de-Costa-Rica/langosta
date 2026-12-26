// Stacked, the article or picture folds away to one line, so the comments come up, and opens again.

import { report, until } from "./common.js";

async function check() {
  const button = await until(() => document.querySelector(".inline-src .fold-btn"));
  if (!button) return "no Fold button";
  const section = button.closest(".inline-src");
  const comments = document.querySelector(".cms");
  const before = comments.getBoundingClientRect().top;
  button.click();
  const height = section.getBoundingClientRect().height;
  if (height > 60 || comments.getBoundingClientRect().top >= before) return `folded, it is ${height} px high`;
  if (button.getAttribute("aria-expanded") !== "false") return "folded, the button says it is open";
  const line = button.parentNode.getBoundingClientRect();
  if (document.elementFromPoint(line.right - 20, line.top + 10) !== button) return "only a part of the line folds";
  button.click();
  return section.getBoundingClientRect().height > height ? "ok" : "it does not open again";
}

check().then(report, (error) => report(String(error)));
