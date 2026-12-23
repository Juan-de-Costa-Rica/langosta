// The comment section of a post: the tree, sorting, finding and folding.

import { chip, data, el, topicOf } from "./dom.js";
import { richText, plainText } from "./text.js";
import { markOf } from "./comment-marks.js";

/** Comments at or below this score stay readable but quiet. */
const BURIED_SCORE = -10;

/** The comments on Reddit, or the ones kept when that is unknown. */
export function totalOf(thread) {
  return thread.post.comments_total || thread.comments.length;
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

const markIn = (comment) => markOf(comment, comment.sub || data.post.sub);

/** "thanks", "lol": a reply these fold into one line. */
function isShort(comment) {
  const short = plainText(comment.body).length < 70;
  return comment.depth > 0 && !comment.op && !comment.kids.length && !/<img/.test(comment.body) && short && comment.score_n < 25 && !markIn(comment);
}

/** Whether the comment, its author or a reply under it holds `query`. */
function mentions(comment, query) {
  return `${comment.author} ${plainText(comment.body)}`.toLowerCase().includes(query) || comment.kids.some((kid) => mentions(kid, query));
}

function commentView(comment, bestId) {
  if (comment.bot) {
    return el("details", { class: "cm bot" }, el("summary", {}, `🤖 ${comment.author} notice`), richText("md", comment.body));
  }
  const body = richText("md cm-body", comment.body);
  const long = comment.body.length > 1100;
  if (long) body.classList.add("clamp");
  const toggleFold = () => element.classList.toggle("folded");
  const buried = comment.score_n <= BURIED_SCORE;
  const classes = ["cm", `d${comment.depth}`, comment.id === bestId && "best", buried && "neg", comment.subColor && comment.depth === 0 && "has-sub"];
  const element = el("div", { class: classes.filter(Boolean).join(" "), id: "c-" + comment.id, "data-score": comment.score_n,
    style: comment.subColor ? `--sc:${comment.subColor}` : null },
  el("div", { class: "gut" },
    el("button", { class: "pill", title: "Fold", "aria-label": `${comment.score || "No"} points, fold or open`, onclick: toggleFold }, comment.score || "•"),
    el("button", { class: "rail", title: "Fold this branch", tabindex: "-1", "aria-hidden": "true", onclick: toggleFold })),
  el("div", { class: "cm-main" },
    commentHead(comment, bestId, buried, (e) => { if (!e.target.closest("a, button")) toggleFold(); }),
    body,
    long ? el("button", { class: "more", onclick: (e) => { body.classList.remove("clamp"); e.target.remove(); } }, "Read more ▾") : "",
    comment.kids.length ? replies(comment, bestId) : ""));
  return element;
}

/** The name line; a click on it folds the comment, which then shows its first words. */
function commentHead(comment, bestId, buried, onclick) {
  const hidden = sizeOf(comment) - 1;
  const subTopic = () => ({ color: comment.subColor || topicOf(comment.sub).color });
  return el("div", { class: "cm-head", onclick, title: "Click to fold" },
    // A story's mixed list: each answer names its sub.
    comment.sub && comment.depth === 0 ? chip(comment, subTopic()) : "",
    el("b", {}, comment.author || "[deleted]"),
    comment.op ? el("span", { class: "op" }, "OP") : "",
    comment.id === bestId ? el("span", { class: "top" }, "★ Top answer") : "",
    markIn(comment),
    buried ? el("span", { class: "neg-tag" }, "▼ buried") : "",
    comment.flair ? el("span", { class: "cm-flair" }, comment.flair) : "",
    el("span", { class: "muted" }, comment.age),
    el("span", { class: "snippet" }, plainText(comment.body).slice(0, 160) || "[picture]"),
    el("span", { class: "folded-n muted" }, hidden ? `${hidden} hidden` : ""));
}

function replies(comment, bestId) {
  const full = comment.kids.filter((kid) => !isShort(kid));
  const short = comment.kids.filter(isShort);
  return el("div", { class: "cm-kids" }, ...full.map((kid) => commentView(kid, bestId)),
    short.length ? el("details", { class: "shorts" },
      el("summary", {}, `+${short.length} short ${short.length > 1 ? "replies" : "reply"}: `,
        el("span", { class: "muted" }, short.map((kid) => plainText(kid.body)).join(" · ").slice(0, 90))),
      ...short.map((kid) => commentView(kid, bestId))) : "");
}

/** The best-scored top-level answer. */
function topAnswer(comments) {
  return comments.filter((comment) => !comment.bot && comment.depth === 0).sort((a, b) => b.score_n - a.score_n)[0];
}

// The section with its tools. `mixed` comments join several subs' threads, each answer
// with "mix" (its place in its own thread) and "si" (which thread).
export function commentSection(thread, { mixed = false } = {}) {
  const roots = tree(thread.comments);
  const best = topAnswer(thread.comments);
  const list = el("div", { class: "cm-list" });
  let sort = "top";
  let query = "";
  // A big sub's scores dwarf a small one's, so mixed subs take turns.
  const byTop = (a, b) => (b.bot ? -1 : 0) - (a.bot ? -1 : 0) || (mixed ? a.mix - b.mix || a.si - b.si : b.score_n - a.score_n);
  const draw = () => {
    let shown = [...roots];
    if (sort === "top") shown.sort(byTop);
    if (query) shown = shown.filter((comment) => mentions(comment, query));
    list.replaceChildren(...shown.map((comment) => commentView(comment, best && best.id)));
  };
  const button = (label, onclick) => el("button", { class: "tool", onclick }, label);
  const sortBy = (name) => (e) => {
    sort = name;
    section.querySelectorAll(".seg .tool").forEach((other) => other.classList.toggle("on", other === e.target));
    draw();
  };
  const section = el("section", { class: "cms" },
    el("div", { class: "cm-tools" },
      el("h2", {}, `${totalOf(thread).toLocaleString()} comments`, el("small", { class: "muted" }, ` · showing ${thread.comments.length}`)),
      el("div", { class: "seg" }, button("Top", sortBy("top")), button("In order", sortBy("order"))),
      button("Fold replies", () => list.querySelectorAll(".cm.d0").forEach((x) => x.classList.toggle("kids-folded"))),
      el("input", { type: "search", placeholder: "Find in comments…", "aria-label": "Find in comments", oninput: (e) => { query = e.target.value.toLowerCase(); draw(); } })),
    list);
  section.querySelector(".seg .tool").classList.add("on");
  draw();
  return section;
}
