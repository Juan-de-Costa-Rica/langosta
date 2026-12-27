// In a comment, a link to a post opens here. A sub, a person and a form have no page here, so they open on Reddit.

import { report, until } from "./common.js";

const HERE = ["/r/books/comments/other1/x/", "/r/books/s/AbC123", "/user/someone/comments/abc123/x/", "/abc123"];
const ON_REDDIT = ["/r/books", "/r/books/wiki/faq", "/u/someone", "/message/compose/?to=Bot", "/submit/?title=x"];

async function check() {
  const links = await until(() => {
    const found = [...document.querySelectorAll("a")].filter((link) => /^link \d$/.test(link.textContent));
    return found.length === HERE.length + ON_REDDIT.length && found;
  });
  if (!links) return "the links are not there";
  for (const [i, path] of [...HERE, ...ON_REDDIT].entries()) {
    const isHere = i < HERE.length;
    if (links[i].getAttribute("href") !== (isHere ? path : "https://www.reddit.com" + path)) return `${path} opens ${links[i].href}`;
    if (links[i].target !== (isHere ? "" : "_blank")) return `${path} opens in ${links[i].target || "the same tab"}`;
  }
  return "ok";
}

check().then(report, (error) => report(String(error)));
