// The page of kept posts: clippings from the paper, the last one first, by month.

import { chip, commentsSaid, data, el, mastMark, renew } from "./dom.js";
import { sign } from "./icons.js";
import { keepButton } from "./keep.js";
import { getJson } from "./requests.js";
import { goBackToList } from "./way-back.js";

const FIND_FROM = 9; // posts, before a search box is worth its room
const COLUMN = 270; // the least width of a column, in px
const GAP = 16;

export function keptPage() {
  draw();
  let width = innerWidth;
  addEventListener("resize", () => { if (innerWidth !== width) { width = innerWidth; pinAll(); } });
  document.fonts?.ready.then(pinAll); // headlines may take another line in the right font
  // Back from a post that was let go there.
  const isReturn = performance.getEntriesByType("navigation")[0]?.type === "back_forward";
  addEventListener("pageshow", async ({ persisted }) => {
    const fresh = persisted || isReturn ? await getJson("/kept.json") : null;
    if (!fresh || String(fresh.posts.map(({ id }) => id)) === String(data.posts.map(({ id }) => id))) return;
    renew(fresh);
    document.querySelector("main").remove();
    draw();
  });
}

function draw() {
  const months = byMonth(data.posts);
  document.body.append(el("main", { class: "home-wrap kept-page" },
    el("header", { class: "home-head" },
      el("div", { class: "masthead" }, el("div", { class: "kicker" }, el("a", { class: "home-link", href: "/hn/" }, data.name)),
        el("h1", {}, el("a", { href: "/hn/", "aria-hidden": "true", tabindex: "-1" }, mastMark()), "Kept")),
      el("div", { class: "head-right" }, data.posts.length >= FIND_FROM ? findBox() : "",
        el("a", { class: "th-back", href: "/hn/", onclick: goBackToList }, "‹ All posts"))),
    data.posts.length ? months.map(([name, posts]) => month(name, posts, months.length > 1)) : nothingYet(),
    el("p", { class: "muted none-found", role: "status", hidden: "" }, "Nothing you kept has these words.")));
  pinAll();
}

/** Pin each clipping under the shortest column, so they read from left to right and leave no holes. In the page they stay in order. */
function pinAll() {
  for (const board of document.querySelectorAll(".cuttings")) {
    const count = Math.max(1, Math.floor((board.clientWidth + GAP) / (COLUMN + GAP)));
    const width = (board.clientWidth - GAP * (count - 1)) / count;
    const cards = [...board.children].filter((card) => !card.hidden);
    cards.forEach((card) => { card.style.width = `${width}px`; });
    const heights = cards.map((card) => card.offsetHeight);
    const ends = Array(count).fill(0);
    cards.forEach((card, i) => {
      const column = ends.indexOf(Math.min(...ends));
      card.style.left = `${column * (width + GAP)}px`;
      card.style.top = `${ends[column]}px`;
      ends[column] += heights[i] + GAP;
    });
    board.style.height = `${Math.max(...ends) - GAP}px`;
  }
}

const monthOf = (iso) => new Date(iso).toLocaleDateString(undefined, { month: "long", year: "numeric" });

function byMonth(posts) {
  const months = new Map();
  for (const post of posts) {
    const name = monthOf(post.kept_at);
    months.set(name, [...months.get(name) || [], post]);
  }
  return [...months];
}

function month(name, posts, isNamed) {
  return el("section", { class: "kept-month" }, isNamed ? el("h2", { class: "sec-label" }, name) : "", el("div", { class: "cuttings" }, posts.map(cutting)));
}

/** One clipping. Let go, it stays where it is, faded, until the page is left: the bookmark brings it back. */
function cutting(post) {
  const page = "/hn/posts/" + post.id;
  const card = el("article", { class: "cutting" + (post.pic ? "" : " no-pic") + (post.title.length > 110 ? " long" : "") },
    post.pic ? cutPicture(post, page) : "",
    el("a", { class: "cut-title", href: page }, post.title),
    post.excerpt ? el("p", { class: "cut-words" }, post.excerpt) : "",
    el("footer", {}, chip(post), el("span", {}, commentsSaid(post.comments_n)), keepButton(Object.assign(post, { kept: true }), { says: false, onchange: (isKept) => card.classList.toggle("dropped", !isKept) })));
  card.dataset.find = [post.title, post.excerpt, post.sub, post.domain].join(" ").toLowerCase();
  return card;
}

/** Loaded when it comes into sight, for a kept picture can weigh megabytes. One that is gone gives way to the small one, or to the words. */
function cutPicture(post, page) {
  const small = post.thumb && post.thumb !== post.pic ? [post.thumb] : [];
  const picture = el("img", { src: post.pic, alt: "", loading: "lazy", decoding: "async", onerror: () => {
    if (small.length) {
      picture.src = small.pop();
      return;
    }
    const card = frame.closest(".cutting");
    frame.remove();
    card.classList.add("no-pic");
    pinAll();
  } });
  const frame = el("a", { class: "cut-pic", href: page, tabindex: "-1", "aria-hidden": "true" }, picture, post.is_video ? el("span", { class: "th-badge" }, sign("play")) : "");
  return frame;
}

function findBox() {
  return el("input", { class: "find-kept", type: "search", placeholder: "Find in what you kept", "aria-label": "Find in what you kept", oninput: ({ target }) => {
    const words = target.value.toLowerCase().split(/\s+/).filter(Boolean);
    let found = 0;
    for (const section of document.querySelectorAll(".kept-month")) {
      const shown = [...section.querySelectorAll(".cutting")].filter((card) => {
        card.hidden = !words.every((word) => card.dataset.find.includes(word));
        return !card.hidden;
      });
      section.hidden = !shown.length;
      found += shown.length;
    }
    document.querySelector(".none-found").hidden = found > 0;
    pinAll();
  } });
}

function nothingYet() {
  return el("section", { class: "finished" }, el("div", { class: "fin-rule" }), el("h2", {}, "Nothing kept yet."),
    el("p", { class: "muted" }, "The bookmark ", el("span", { class: "keep-sample" }, sign("keep")), " on a post keeps it here, with its article, pictures and comments. It stays, even when Reddit removes it."));
}
