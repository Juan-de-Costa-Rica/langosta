// The post's own source: its article or pictures, in the pane and inline, and the cards that stand for them.

import { data, el, pictureStyle, pressable } from "./dom.js";
import { articleView, copyNote, readTime } from "./article.js";
import { isGif, picture, stillOf } from "./gif.js";
import { drawMini } from "./listen.js";
import { listenChip } from "./listen-controls.js";
import { outsideCard, outsidePlayer } from "./outside-players.js";
import { pausePlayers } from "./video.js";

const siteOf = (link) => (link.match(/^https?:\/\/(?:www\.)?([^/]+)/) || [])[1];

function pictures(urls) {
  return urls.map((url) => picture(url, "big-img"));
}

// {inline, card, columnPicture, present, onFold}: fills the pane, and returns the parts of the
// column. `present` goes false when the article fails to load.
export function ownSource(page) {
  const { split } = page;
  const post = data.post;
  const pane = page.source.firstChild;
  const own = {
    present: split.state.hasSource,
    inline: split.state.hasSource ? el("section", { class: "inline-src" }) : null,
    card: null,
    columnPicture: null,
    onFold: () => {},
  };
  if (post.kind === "article") own.card = split.knownBad ? failCard(post, data.article_state) : articleCard(split, post, null);
  const paneHead = backToComments(split);
  if (post.kind === "image") {
    const urls = post.gallery && post.gallery.length ? post.gallery : [post.image];
    const opens = urls.length > 1 ? `Open the ${urls.length} pictures` : "Open the picture";
    pane.append(paneHead, el("h2", { class: "ar-title pic-title" }, post.title), ...pictures(urls), urls.every(isGif) ? "" : el("div", { class: "hint" }, "Click a picture to zoom to full size."));
    own.inline.append(foldHead(urls.length > 1 ? `${urls.length} pictures` : "Picture", own.inline, () => own.onFold()), ...pictures(urls));
    // One GIF plays where it stands; a still that opens a second picture would ask for two taps.
    own.columnPicture = urls.length === 1 && isGif(urls[0]) ? picture(urls[0], "pp-gif col-only") : el("figure", { class: "pp-image col-only", ...pressable(opens, () => split.setOpen(true)) },
      el("img", { src: stillOf(post.image || (post.gallery || [])[0]), alt: "" }), el("figcaption", {}, `${opens} →`));
  } else if (own.present) {
    const loading = () => el("div", { class: "ar-loading muted" }, `Loading the article from ${post.domain || "the site"}…`);
    pane.append(paneHead, loading());
    own.inline.append(loading());
    loadArticle(page, own, paneHead);
  }
  return own;
}

/** On a phone the source covers the comments, so its first line leads back to them. A wide screen hides it. */
export function backToComments(split) {
  return el("div", { class: "src-head" }, el("span", {}, split.sourceName),
    el("button", { class: "tool", onclick: () => split.setOpen(false) }, "‹ Back to comments"));
}

async function loadArticle(page, own, paneHead) {
  const { split } = page;
  const post = data.post;
  try {
    const article = await (await fetch(`/hn/posts/${post.id}/article.json`)).json();
    if (article.error) throw new Error(article.error);
    showArticle(page, own, paneHead, article);
  } catch (error) {
    // No reader view: fold the split away and show the source card in the column.
    // Another source of the story may be on screen by now, and stays.
    const isShown = !page.source.firstChild.hidden;
    own.present = false;
    own.inline.remove();
    own.inline = null;
    const card = failCard(post, String(error.message || ""));
    own.card.replaceWith(card);
    own.card = card;
    if (!isShown) return;
    split.state.hasSource = false;
    split.setOpen(false);
  }
}

function showArticle(page, own, paneHead, article) {
  const { split, talk } = page;
  const post = data.post;
  // Listen from the post card too, so the article plays while the comments are read.
  const meta = data.tts && article.paragraphs.length && talk.querySelector(".pp-meta");
  if (meta) meta.append(listenChip(post.id, article));
  page.source.firstChild.replaceChildren(paneHead, articleView(article, post.id));
  const head = foldHead(`${article.site}${copyNote(article)} · ${readTime(article)}`, own.inline, own.onFold);
  own.inline.replaceChildren(head, articleView(article, post.id));
  // An article headline that repeats the post title is hidden in the stacked layout.
  const start = (text) => (text || "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  const title = start(post.title);
  const headline = start(article.title);
  if (headline.startsWith(title.slice(0, 40)) || title.startsWith(headline.slice(0, 40))) own.inline.classList.add("same-title");
  const card = articleCard(split, post, article);
  own.card.replaceWith(card);
  own.card = card;
}

/** The slim "read beside the comments" card; `article` is null while loading. */
function articleCard(split, post, article) {
  return el("button", { class: "open-src", onclick: () => split.setOpen(true) },
    el("span", { class: "th", style: pictureStyle((article && article.image) || post.thumb) }),
    el("span", { style: "min-width:0" },
      el("span", { class: "k" }, article ? `${article.site} · ${readTime(article)}` : post.domain || "Article"),
      el("span", { class: "h" }, article ? article.title : post.title)),
    el("span", { class: "go" }, "Read the article →"));
}

/** For a link that cannot be read here: the site, the reason and the ways out. */
function failCard(post, reason) {
  const outside = reason === "not an article" && outsidePlayer(post.link);
  if (outside) return outsideCard(outside, post);
  const site = post.domain || siteOf(post.link) || "the site";
  const why = reason === "not an article" ? `A link to ${site}.` : `Can't show it here: ${reason}.`;
  const copy = () => el("a", { class: "tool", href: "https://removepaywall.co/search?url=" + encodeURIComponent(post.link), target: "_blank",
    rel: "noopener", title: "removepaywall.co tries archive.today, Wayback and a proxy" }, "Find a copy ↗");
  return el("div", { class: "src-fail" },
    el("span", { class: "th", style: pictureStyle(post.thumb) }),
    el("span", { class: "sf-text" }, el("span", { class: "k" }, site), el("span", { class: "sf-why" }, why)),
    el("span", { class: "sf-links" },
      el("a", { class: "tool", href: post.link, target: "_blank", rel: "noopener" }, "Open ↗"),
      reason === "not an article" ? "" : copy()));
}

/** The head of an inline source: what it is, with an arrow. A click anywhere on the line folds the source away or opens it. */
export function foldHead(label, section, onFold) {
  const button = el("button", { class: "fold-btn k", "aria-expanded": String(!section.classList.contains("folded")),
    onclick: () => setFolded(section, !section.classList.contains("folded"), onFold) }, label);
  return el("div", { class: "inline-head" }, button);
}

export function setFolded(section, folded, onFold) {
  section.classList.toggle("folded", folded);
  section.querySelector(".fold-btn")?.setAttribute("aria-expanded", String(!folded));
  if (folded) {
    pausePlayers(section);
    section.scrollIntoView({ block: "nearest" });
  }
  drawMini();
  onFold();
}
