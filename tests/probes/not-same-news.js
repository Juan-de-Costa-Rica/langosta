// "Not the same news" takes a sub out of the story in place: no reload, and the rest of the page as it was.

import { report, until, wait } from "./common.js";

const all = (selector) => [...document.querySelectorAll(selector)];

async function check() {
  if (!await until(() => document.querySelector(".cm.has-sub"))) return "not mixed on open";
  window.confirm = () => true;
  const own = document.querySelector(".cm.d0:not(.has-sub), .cm.d0").id;
  document.getElementById(own).querySelector(".pill").click();
  const sort = document.querySelectorAll(".cm-tools .seg .tool")[1];
  sort.click();
  all(".post-pill")[1].click();
  const button = await until(() => document.querySelector(".src-alt .apart-btn"));
  if (!button) return "no button";
  button.click();
  if (!await until(() => !document.querySelector(".mix-subs:not([hidden])"))) return "the row of subs stayed";
  await wait(300);
  const problems = [];
  if (all(".post-pill").length) problems.push("a source is still offered");
  if (all(".cm.has-sub").length) problems.push("its comments are still here");
  if (all(".src-alt").length) problems.push("its source is still here");
  if (all(".pp-meta .chip").length !== 1) problems.push("the card still speaks of a story");
  if (!document.querySelector(".src-inner .ar")?.offsetHeight) problems.push("the own article is not back");
  if (!document.getElementById(own).classList.contains("folded")) problems.push("a folded comment opened");
  if (document.querySelectorAll(".cm-tools .seg .tool")[1].getAttribute("aria-pressed") !== "true") problems.push("the order changed");
  return problems.join(", ") || "ok";
}

check().then(report, (error) => report(String(error)));
