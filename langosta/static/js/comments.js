// The comment section of a post: the tree, sorting, finding and folding.

import { chip, data, el, reveal, topicOf } from "./dom.js";
import { richText, plainText } from "./text.js";
import { markOf } from "./comment-marks.js";
import { sign } from "./icons.js";

/** Comments at or below this score stay readable but quiet. */
const BURIED_SCORE = -10;

/** Finding waits for this pause in the typing: on a slow phone one search of 500 comments takes a second. */
const TYPING_MS = 200;

/** A long thread is drawn about this many comments at a time, so that a slow phone shows the first ones at once. */
const PIECE = 20;

const SORTS = [["top", "Top"], ["order", "In order"]];

/** The comments on Reddit. Its own count leaves some out and may be older than the ones we have. */
export function totalOf(thread) {
  return Math.max(thread.post.comments_total || 0, thread.comments.length);
}

/** The flat depth-tagged list as top-level comments, each with `kids`. */
function tree(list) {
  const roots = [];
  const stack = [];
  for (const comment of list) {
    const node = { ...comment, kids: [] };
    while (stack.length && stack[stack.length - 1].depth >= comment.depth) stack.pop();
    (stack.length ? stack[stack.length - 1].kids : roots).push(node);
    stack.push(node);
  }
  return roots;
}

function sizeOf(comment) {
  return 1 + comment.kids.reduce((total, kid) => total + sizeOf(kid), 0);
}

/** The plain text of a comment, worked out once: that is slow for a whole thread. */
const textOf = (comment) => (comment.text ??= plainText(comment.body));

const markIn = (comment) => markOf(comment, comment.sub || data.post.sub);

/** "thanks", "lol": a reply these fold into one line. */
function isShort(comment) {
  return comment.depth > 0 && !comment.op && !comment.kids.length && !/<img/.test(comment.body) && comment.score_n < 25 && textOf(comment).length < 70 && !markIn(comment);
}

/** The element of a comment, also kept as its `view`. */
function commentView(comment, bestId) {
  if (comment.bot) {
    comment.view = el("details", { class: "cm bot" }, el("summary", {}, `${comment.author} notice`), richText("md", comment.body),
      ...comment.kids.map((kid) => commentView(kid, bestId)));
    return comment.view;
  }
  const body = richText("md cm-body", comment.body);
  const long = comment.body.length > 1100;
  if (long) body.classList.add("clamp");
  const parts = () => [...element.querySelectorAll(":scope > .cm-main > :is(.cm-body, .cm-kids)")];
  const toggleFold = () => { if (!element.classList.toggle("folded")) reveal(...parts()); };
  const buried = comment.score_n <= BURIED_SCORE;
  const classes = ["cm", `d${comment.depth}`, comment.id === bestId && "best", buried && "neg", comment.subColor && comment.depth === 0 && "has-sub"];
  const element = el("div", { class: classes.filter(Boolean).join(" "), id: "c-" + comment.id, "data-score": comment.score_n,
    style: comment.subColor ? `--sc:${comment.subColor}` : null },
  el("div", { class: "gut" },
    el("button", { class: /\d/.test(comment.score) ? "pill" : "pill unscored", title: "Fold or open", "aria-label": `${comment.score || "No"} points, fold or open`, onclick: toggleFold }, comment.score || "•"),
    el("button", { class: "rail", title: "Fold this branch", tabindex: "-1", "aria-hidden": "true", onclick: toggleFold })),
  el("div", { class: "cm-main" },
    commentHead(comment, bestId, buried, (e) => { if (!e.target.closest("a, button")) toggleFold(); }),
    body,
    long ? el("button", { class: "more", onclick: (e) => { body.classList.remove("clamp"); e.currentTarget.remove(); element.classList.add("whole"); } }, "Read more", sign("down")) : "",
    comment.kids.length ? replies(comment, bestId) : "",
    comment.kids.length && comment.depth === 0 ? repliesLine(comment, () => { element.classList.remove("kids-folded"); reveal(parts()[1]); }) : ""));
  comment.view = element;
  return element;
}

/** The name line; a click on it folds the comment, which then shows its first words. */
function commentHead(comment, bestId, buried, onclick) {
  const hidden = sizeOf(comment) - 1;
  const subTopic = () => ({ color: comment.subColor || topicOf(comment.sub).color });
  return el("div", { class: "cm-head", onclick },
    // A story's mixed list: each answer names its sub.
    comment.sub && comment.depth === 0 ? chip(comment, subTopic()) : "",
    el("b", {}, comment.author || "[deleted]"),
    comment.op ? el("span", { class: "op" }, "OP") : "",
    comment.id === bestId ? el("span", { class: "top" }, el("i", {}, "★"), " Top answer") : "",
    markIn(comment),
    buried ? el("span", { class: "neg-tag" }, "buried") : "",
    comment.flair ? el("span", { class: "cm-flair" }, comment.flair) : "",
    el("span", { class: "muted" }, comment.age),
    el("span", { class: "snippet" }, textOf(comment).slice(0, 160) || "[picture]"),
    el("span", { class: "folded-n muted dotted" }, hidden ? `${hidden} hidden` : ""));
}

/** What stands for the replies after "Fold replies"; a click opens those of this comment. */
function repliesLine(comment, onclick) {
  const count = sizeOf(comment) - 1;
  return el("button", { class: "kids-line dotted", onclick }, `${count} ${count > 1 ? "replies" : "reply"}`);
}

function replies(comment, bestId) {
  const full = comment.kids.filter((kid) => !isShort(kid));
  const short = comment.kids.filter(isShort);
  return el("div", { class: "cm-kids" }, ...full.map((kid) => commentView(kid, bestId)),
    short.length ? el("details", { class: "shorts" },
      el("summary", {}, `+${short.length} short ${short.length > 1 ? "replies" : "reply"}: `,
        el("span", { class: "muted" }, short.map(textOf).join(" · ").slice(0, 90))),
      ...short.map((kid) => commentView(kid, bestId))) : "");
}

/** The best-scored top-level answer. */
function topAnswer(comments) {
  return comments.filter((comment) => !comment.bot && comment.depth === 0).sort((a, b) => b.score_n - a.score_n)[0];
}

const moreButton = (view) => view.querySelector(":scope > .cm-main > .more");
const shortReplies = (view) => view.querySelector(":scope > .cm-main > .cm-kids > .shorts");

/** `fresh` shows the answer that `old` showed: what the reader folded or opened in it stays so. */
function keepState(old, fresh) {
  for (const before of [old, ...old.querySelectorAll(".cm[id]")]) {
    const now = before.id === fresh.id ? fresh : fresh.querySelector("#" + CSS.escape(before.id));
    if (!now) continue;
    for (const state of ["folded", "kids-folded"]) now.classList.toggle(state, before.classList.contains(state));
    if (before.classList.contains("whole")) moreButton(now)?.click();
    if (shortReplies(before)?.open && shortReplies(now)) shortReplies(now).open = true;
  }
}

const wordsOf = (comment) => (comment.words ??= `${comment.author} ${textOf(comment)}`.toLowerCase());
const isHit = (comment, query) => wordsOf(comment).includes(query);

/** Whether the comment or a reply under it holds `query`. */
const holds = (comment, query) => isHit(comment, query) || comment.kids.some((kid) => holds(kid, query));

/** Open what hides `query` in a drawn comment that holds it: folds, short replies and "Read more". */
function openAround(comment, query) {
  const { view } = comment;
  const found = comment.kids.filter((kid) => holds(kid, query));
  found.forEach((kid) => openAround(kid, query));
  if (comment.bot) view.open = true;
  view.classList.remove("folded");
  if (found.length) view.classList.remove("kids-folded");
  if (found.some(isShort) && shortReplies(view)) shortReplies(view).open = true;
  if (isHit(comment, query)) moreButton(view)?.click();
}

/** Color each `query` in `list`, in browsers that can. */
function highlight(list, query) {
  if (!window.CSS?.highlights) return;
  const found = [];
  const wanted = new RegExp(query.replace(/[\\^$.*+?()[\]{}|/]/g, "\\$&").replace(/\s+/g, "\\s+"), "gi");
  const texts = document.createTreeWalker(list, NodeFilter.SHOW_TEXT);
  while (query && texts.nextNode()) {
    for (const { 0: words, index } of texts.currentNode.data.matchAll(wanted)) {
      const range = new Range();
      range.setStart(texts.currentNode, index);
      range.setEnd(texts.currentNode, index + words.length);
      found.push(range);
    }
  }
  CSS.highlights.set("found", new Highlight(...found));
}

/** Draws the next piece of the section on the page; false when all of it is there. */
let drawPiece = () => false;

/** Draw on at once until `isEnough` says so or no comment is left. */
function drawUntil(isEnough) {
  while (!isEnough()) {
    if (!drawPiece()) return;
  }
}

const drawRest = () => drawUntil(() => false);

/** Draw on until the comment that `find` gives is there and can stand at `top` in `scroller`, with comments under it down to the edge. */
export function drawTo(find, scroller, top = scroller.getBoundingClientRect().top) {
  const room = scroller.getBoundingClientRect().bottom - top;
  const under = (comment) => document.querySelector(".cm-list").getBoundingClientRect().bottom - comment.getBoundingClientRect().top;
  drawUntil(() => find() && under(find()) >= room);
}

// Print and the browser's own search see only what is drawn.
addEventListener("beforeprint", drawRest);
addEventListener("keydown", (e) => {
  if (e.key === "F3" || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "f")) drawRest();
});

/** How the reader looks at the comments; `answers` are the drawn ones by id, those out of sight too. */
export const newView = () => ({ sort: "top", query: "", answers: new Map() });

// The section with its tools. `mixed` comments join several subs' threads, each answer
// with "mix" (its place in its own thread) and "si" (which thread). `view` ({sort, query, answers}) outlives
// the section, so the next one looks the same. `color` is that of the line beside an answer that brings none of its own.
export function commentSection(thread, { mixed = false, view = newView(), color = topicOf(data.post.sub).color } = {}) {
  const roots = tree(thread.comments);
  const best = topAnswer(thread.comments);
  const list = el("div", { class: "cm-list" });
  /** The element of an answer, made when it is first needed, in the state its last one had. */
  const viewOf = (comment) => {
    if (comment.view) return comment.view;
    const fresh = commentView(comment, best?.id);
    const old = view.answers.get(fresh.id);
    if (old) keepState(old, fresh);
    if (fresh.id) view.answers.set(fresh.id, fresh);
    return fresh;
  };
  // A big sub's scores dwarf a small one's, so mixed subs take turns.
  const isBest = (comment) => Number(comment.id === best?.id);
  const byTop = (a, b) => (b.bot ? -1 : 0) - (a.bot ? -1 : 0) || isBest(b) - isBest(a) || (mixed ? a.mix - b.mix || a.si - b.si : b.score_n - a.score_n);
  let coming;
  const draw = () => {
    const query = view.query.trim().toLowerCase();
    const shown = query ? roots.filter((comment) => holds(comment, query)) : [...roots];
    if (view.sort === "top") shown.sort(byTop);
    let next = 0;
    drawPiece = () => {
      const views = [];
      let size = 0;
      while (next < shown.length && size < PIECE) {
        const comment = shown[next++];
        size += sizeOf(comment);
        views.push(viewOf(comment));
        if (query) openAround(comment, query);
      }
      list.append(...views);
      if (next === shown.length) list.style.minHeight = "";
      return views.length > 0;
    };
    const comeIn = () => { if (list.isConnected && drawPiece()) coming = setTimeout(comeIn); };
    clearTimeout(coming);
    list.style.minHeight = `${list.offsetHeight}px`; // until the last piece: a page that shrinks would jump
    list.replaceChildren(...query && !shown.length ? [el("p", { class: "muted" }, "No comment says that.")] : []);
    drawPiece();
    if (query) drawRest();
    else drawUntil(hasAddressed);
    coming = setTimeout(comeIn);
    highlight(list, query);
  };
  /** Whether the comment that the address names, if any, is drawn: the browser looks for it only once. */
  const hasAddressed = () => !location.hash.startsWith("#c-") || Boolean(list.querySelector("#" + CSS.escape(location.hash.slice(1))));
  const button = (label, onclick) => el("button", { class: "tool", onclick }, label);
  const sorts = SORTS.map(([, label], i) => button(label, () => sortBy(SORTS[i][0])));
  const sortBy = (name) => {
    view.sort = name;
    sorts.forEach((one, i) => {
      one.classList.toggle("on", SORTS[i][0] === name);
      one.setAttribute("aria-pressed", SORTS[i][0] === name);
    });
    draw();
  };
  const kept = thread.comments.length;
  const total = totalOf(thread);
  /** Fold the replies of every comment, or open them all when none is left to fold. */
  const foldReplies = () => {
    drawRest();
    const answers = [...list.querySelectorAll(".cm.d0:has(> .cm-main > .cm-kids)")];
    const isAnyOpen = answers.some((answer) => !answer.classList.contains("kids-folded"));
    answers.forEach((answer) => answer.classList.toggle("kids-folded", isAnyOpen));
  };
  let typing;
  const find = (e) => {
    view.query = e.target.value;
    clearTimeout(typing);
    typing = setTimeout(() => { if (list.isConnected) draw(); }, TYPING_MS); // another section may stand here by then
  };
  const section = el("section", { class: "cms", style: `--sc:${color}` },
    el("div", { class: "cm-tools" },
      el("h2", {}, `${total.toLocaleString()} ${total === 1 ? "comment" : "comments"}`, kept < total ? el("small", { class: "muted" }, ` · showing ${kept.toLocaleString()}`) : ""),
      el("div", { class: "seg" }, ...sorts),
      button("Fold replies", foldReplies),
      el("input", { type: "search", placeholder: "Find in comments…", "aria-label": "Find in comments", value: view.query, oninput: find })),
    list);
  sortBy(view.sort);
  return section;
}
