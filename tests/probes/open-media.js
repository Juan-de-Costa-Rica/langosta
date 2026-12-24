// News from another tab waits while a picture is open in the list, and shows once it is closed.

import { report, until, wait } from "./common.js";

const row = (id) => document.querySelector(`.row[data-id="${id}"]`);

async function check() {
  await until(() => row("picture1"));
  row("picture1").querySelector(".th").click();
  if (!await until(() => row("picture1").querySelector(".expando img"))) return "no picture";
  await fetch("/posts/text1");
  dispatchEvent(new StorageEvent("storage", { key: "post-opened" }));
  await wait(500);
  if (!row("picture1").querySelector(".expando img")) return "the picture closed";
  if (row("text1").classList.contains("read")) return "the list changed under the picture";
  row("picture1").querySelector(".th").click();
  return await until(() => row("text1").classList.contains("read")) ? "ok" : "the news never showed";
}

check().then(report, (error) => report(String(error)));
