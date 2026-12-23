// Two posts of a story that link one page: the other's button keeps the article on screen, with no second load.

import { report, until, wait } from "./common.js";

async function check() {
  if (!await until(() => document.querySelector(".inline-src .fold-btn"))) return "own article never showed";
  let loads = 0;
  const plainFetch = window.fetch;
  window.fetch = (url, ...rest) => {
    if (String(url).includes("article.json")) loads++;
    return plainFetch(url, ...rest);
  };
  const pill = document.querySelector(".post-row .post-pill:nth-of-type(2)");
  if (!pill) return "no post row";
  pill.click();
  await wait(800);
  const own = document.querySelector(".talk-inner > .inline-src:not(.src-alt)");
  const other = document.querySelector(".talk-inner > .src-alt");
  const title = document.querySelector(".pp-title").textContent;
  const problems = [];
  if (loads) problems.push(`${loads} article loads`);
  if (!own || own.hidden) problems.push("own article hidden");
  if (other && !other.hidden) problems.push("second section shown");
  if (title !== pill.title) problems.push(`title "${title}"`);
  if (pill.classList.contains("off")) problems.push("pill not lit");
  return problems.join(", ") || "ok";
}

check().then(report, (error) => report(String(error)));
