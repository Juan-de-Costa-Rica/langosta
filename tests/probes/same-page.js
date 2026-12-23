// Two posts of a story that link one page are one source: no row to choose from, and the comments of both subs.

import { report, until } from "./common.js";

async function check() {
  if (!await until(() => document.querySelector(".inline-src .fold-btn"))) return "own article never showed";
  if (!await until(() => document.querySelector(".cm.has-sub"))) return "comments not mixed";
  const problems = [];
  if (document.querySelector(".post-pill")) problems.push("a button for the same page");
  if (document.querySelectorAll(".pp-meta .chip").length !== 2) problems.push("the card does not name both subs");
  if (document.querySelectorAll(".mix-subs .mix-sub").length !== 2) problems.push("no button per sub");
  return problems.join(", ") || "ok";
}

check().then(report, (error) => report(String(error)));
