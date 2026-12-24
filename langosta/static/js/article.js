// The linked article as a reader view.

import { data, el } from "./dom.js";
import { lightbox } from "./lightbox.js";
import { listenBar, listenClick } from "./listen-controls.js";

/** Where the text came from when the site refused the server, else "". */
export function copyNote(article) {
  if (article.copy) return ` · ${article.copy}`;
  return article.archived ? ` · Wayback copy of ${article.archived}` : "";
}

export function readTime(article) {
  return article.start_only ? "the start only" : `${Math.max(1, Math.round(article.words / 230))} min read`;
}

/** The article of post `postId`; the id tells the Listen player which article on the page it reads. */
export function articleView(article, postId) {
  const body = el("div", { class: "ar-body", onclick: listenClick });
  body.innerHTML = article.paragraphs.map((paragraph, i) => `<p data-i="${i}">${paragraph}</p>`).join("");
  const startOnly = `Only the start: ${article.site} keeps the rest behind its paywall, and no free copy has it.`;
  return el("article", { class: "ar", "data-pid": postId },
    el("div", { class: "ar-site" }, article.site, el("span", {}, `${copyNote(article)} · ${readTime(article)}`)),
    el("h2", { class: "ar-title" }, article.title),
    article.byline ? el("div", { class: "ar-by muted" }, `By ${article.byline}`) : "",
    data.tts ? listenBar(postId, article) : "",
    article.image ? el("img", { class: "ar-img", src: article.image, alt: "", onclick: () => lightbox(article.image), onerror: (event) => event.target.remove() }) : "",
    article.start_only && article.dek ? el("p", { class: "ar-dek" }, article.dek) : "",
    body,
    article.start_only ? el("p", { class: "ar-start muted" }, startOnly) : "",
    el("a", { class: "ar-orig", href: article.url, target: "_blank", rel: "noopener" }, `Open on ${article.site} ↗`));
}
