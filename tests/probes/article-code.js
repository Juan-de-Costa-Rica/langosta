// Code in an article (example.com/bridge-code) keeps its lines, and a long one scrolls in its own box on a small phone.

import { report, until } from "./common.js";

const visible = (selector) => [...document.querySelectorAll(selector)].find((element) => element.offsetHeight);

async function check() {
  const code = await until(() => visible(".ar-body pre"));
  if (!code) return "no code";
  if (!code.textContent.startsWith("if (tide < 2) {\n    open(")) return "the lines are lost";
  if (code.closest("p") || code.previousElementSibling?.tagName !== "P" || code.nextElementSibling?.tagName !== "P") return "not between its paragraphs";
  const article = code.closest(".ar");
  article.style.width = "328px"; // of a page 360 px wide
  if (code.scrollWidth <= code.clientWidth) return "the long line does not scroll";
  return article.scrollWidth > 328 ? "the code widens the article" : "ok";
}

check().then(report, (error) => report(String(error)));
