// Sorting keeps folded comments folded; finding opens only what hides a match, and says when there is none.

import { report, until, wait } from "./common.js";

const answer = (id) => document.getElementById(id);

async function check() {
  await until(() => document.querySelector(".cm.has-sub .cm-kids .cm"));
  const problems = [];
  const parent = document.querySelector(".cm.d0:has(.cm-kids .cm)").id;
  const other = document.querySelector(".cm.d0:not(:has(.cm-kids))").id;
  for (const id of [parent, other]) answer(id).querySelector(".pill").click();
  document.querySelectorAll(".cm-tools .seg .tool")[1].click();
  if (!answer(parent).classList.contains("folded")) problems.push("sorting opened a folded comment");
  const input = document.querySelector(".cm-tools input");
  const find = async (words) => { input.value = words; input.dispatchEvent(new Event("input")); await wait(300); };
  const words = answer(parent).querySelector(".cm-kids .cm .cm-body").textContent.trim();
  let draws = 0;
  const watch = new MutationObserver(() => { draws += 1; });
  watch.observe(document.querySelector(".cm-list"), { childList: true });
  for (const part of [words.slice(0, 1), words.slice(0, 2)]) { input.value = part; input.dispatchEvent(new Event("input")); await wait(20); }
  await find(words.toUpperCase());
  if (draws !== 1) problems.push(`typing three times drew the comments ${draws} times`);
  if (answer(parent)?.classList.contains("folded")) problems.push("the match stayed folded");
  if (!CSS.highlights.get("found")?.size) problems.push("nothing is marked");
  await find("reply to the robot");
  if (!document.querySelector(".cm.bot .cm .cm-body")?.offsetHeight) problems.push("a reply to a bot stayed hidden");
  await find("no comment holds this");
  if (!/No comment says that/.test(document.querySelector(".cm-list").textContent)) problems.push("nothing found, and nothing said");
  await find("");
  if (!answer(other)?.classList.contains("folded")) problems.push("a comment without a match opened");
  if (CSS.highlights.get("found").size) problems.push("marks stayed");
  return problems.join(", ") || "ok";
}

check().then(report, (error) => report(String(error)));
