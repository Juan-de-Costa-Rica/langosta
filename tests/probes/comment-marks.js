// Marks: sources and long reads that clear their bar. A marked reply stays out of the folded short ones.

import { report, until } from "./common.js";

async function check() {
  await until(() => document.querySelector(".cm"));
  const marks = [...document.querySelectorAll(".mark")].map((mark) => mark.textContent).sort().join(", ");
  return marks === "§Has sources, §Has sources, ¶1 min read" && !document.querySelector(".shorts .mark") ? "ok" : `marks: ${marks}`;
}

check().then(report, (error) => report(String(error)));
