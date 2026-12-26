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
  if (article.framed && !article.paragraphs.length) return "opens here";
  if (!article.words) return "the start only"; // nobody knows how long the rest is
  return `${Math.max(1, Math.round(article.words / 230))} min read`;
}

/** The article of post `postId`; the id tells the Listen player which article on the page it reads. */
export function articleView(article, postId) {
  const body = el("div", { class: "ar-body", onclick: listenClick });
  body.innerHTML = article.paragraphs.map((paragraph, i) => paragraph.startsWith("<pre>") ? paragraph : `<p data-i="${i}">${paragraph}</p>`).join("");
  return el("article", { class: "ar", "data-pid": postId },
    el("div", { class: "ar-site" }, article.site, el("span", {}, `${copyNote(article)} · ${readTime(article)}`)),
    el("h2", { class: "ar-title" }, article.title),
    article.byline ? el("div", { class: "ar-by muted" }, `By ${article.byline}`) : "",
    data.tts && article.paragraphs.length ? listenBar(postId, article) : "",
    article.image ? el("img", { class: "ar-img", src: article.image, alt: "", onclick: () => lightbox(article.image), onerror: (event) => event.target.remove() }) : "",
    article.start_only && article.dek ? el("p", { class: "ar-dek" }, article.dek) : "",
    body,
    article.start_only && article.paragraphs.length ? el("p", { class: "ar-start muted" }, `That's the start. The rest is on ${article.site}.`) : "",
    article.framed ? readHere(article) : "",
    el("a", { class: "ar-orig", href: article.url, target: "_blank", rel: "noopener" }, `Open on ${article.site} ↗`));
}

/** A button that puts the site's own page in place of its start, and back. The site is not contacted until the click. */
function readHere(article) {
  const button = el("button", { class: "tool read-here", type: "button", "aria-expanded": "false", onclick: () => {
    const isOpen = button.closest(".ar").classList.toggle("reads-here");
    button.textContent = isOpen ? "Close the page" : "Read it here";
    button.setAttribute("aria-expanded", isOpen);
    if (isOpen) button.before(sitePage(article));
    else button.previousSibling.remove();
  } }, "Read it here");
  return button;
}

/** The page may run its scripts, but it cannot take this tab elsewhere, and does not learn where it is shown. */
function sitePage(article) {
  return el("iframe", { class: "site-page", title: article.site, src: article.framed, referrerpolicy: "no-referrer",
    sandbox: "allow-scripts allow-same-origin allow-forms allow-popups allow-popups-to-escape-sandbox" });
}
