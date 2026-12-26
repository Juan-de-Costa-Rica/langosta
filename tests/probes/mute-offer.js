// A sub skipped again and again can be muted from the line its last post leaves.

import { report, until } from "./common.js";

async function check() {
  const row = await until(() => document.querySelector('.row[data-id="text2"]:has(button.skip)'));
  if (!row) return "no post to skip";
  row.querySelector("button.skip").click();
  const mute = await until(() => [...document.querySelectorAll(".skipped-line .tool")].find((one) => one.textContent === "Mute r/books"));
  if (!mute) return `the line says ${document.querySelector(".skipped-line")?.textContent}`;
  mute.click();
  return await until(() => document.querySelector(".skipped-line")?.textContent.startsWith("r/books is off.")) ? "ok" : "it is not muted";
}

check().then(report, (error) => report(String(error)));
