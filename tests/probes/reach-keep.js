// The pointer can go from a row to its bookmark: all the way there it is on the row, or the bookmark would go before the click.

import { report, until } from "./common.js";

function check() {
  const rows = [...document.querySelectorAll(".row:has(> .keep)")];
  if (!rows.some((row) => row.matches(".read")) || !rows.some((row) => !row.matches(".read"))) return "no read and unread rows with a bookmark";
  for (const row of rows) {
    row.scrollIntoView({ block: "center" });
    const from = row.getBoundingClientRect();
    const to = row.querySelector(".keep").getBoundingClientRect();
    if (!to.width) return "no bookmark beside the row";
    for (const y of [from.top + 3, (from.top + from.bottom) / 2, from.bottom - 3]) {
      for (let x = from.right - 4; x < to.right; x += 2) {
        if (!row.contains(document.elementFromPoint(x, y))) return `${row.className}: off the row ${Math.round(x - from.right)} px past its end`;
      }
    }
  }
  return "ok";
}

until(() => document.querySelector(".row > .keep")).then(check).then(report, (error) => report(String(error)));
