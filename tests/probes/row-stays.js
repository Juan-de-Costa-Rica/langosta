// Under the pointer: the ✕ and the bookmark stay where they are when the row's picture opens. After Undo the post has the focus.

import { report, until, wait } from "./common.js";

const row = (id) => document.querySelector(`.row[data-id="${id}"]`);

async function check() {
  await until(() => row("picture1"));
  const tops = () => [".skip", ".keep"].map((name) => Math.round(row("picture1").querySelector(name).getBoundingClientRect().top - row("picture1").getBoundingClientRect().top));
  const before = String(tops());
  row("picture1").querySelector(".th").click();
  if (!await until(() => row("picture1").querySelector(".expando img"))) return "no picture";
  await wait(300);
  if (String(tops()) !== before) return `they moved from ${before} to ${tops()}`;
  row("picture1").querySelector(".th").click();
  const undo = await until(() => document.querySelector(".thin-undo"));
  if (!undo) return "no skipped post";
  const { id } = undo.closest(".row").dataset;
  undo.focus();
  undo.click();
  return await until(() => document.activeElement.closest(".row")?.dataset.id === id && !row(id).matches(".read")) ? "ok" : `the focus went to ${document.activeElement.tagName}`;
}

check().then(report, (error) => report(String(error)));
