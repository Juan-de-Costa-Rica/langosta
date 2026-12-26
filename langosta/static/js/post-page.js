// The post page: the bar, the source pane (article or pictures) and the column of card and comments.

import { ago, data, el, setTabIcon } from "./dom.js";
import { commentSection } from "./comments.js";
import { answerJumper, threadMap } from "./comment-nav.js";
import { postCard } from "./post-card.js";
import { similarLine, storyHeader } from "./story.js";
import { storyComments } from "./story-comments.js";
import { createSplit } from "./split.js";
import { ownSource } from "./sources.js";
import { sourceSwitch } from "./source-switch.js";
import { keepButton } from "./keep.js";
import { local } from "./storage.js";
import { goBackToList } from "./way-back.js";

export function postPage() {
  const thread = { kind: data.post.kind, post: data.post, comments: data.comments };
  const post = thread.post;
  setTabIcon(data.left);
  local.setItem("post-opened", `${post.id} ${Date.now()}`); // a list in another tab hears of it

  const source = el("div", { class: "src" }, el("div", { class: "src-inner" }));
  const talk = el("div", { class: "talk", tabindex: "-1" });
  const bar = el("div", { class: "bar" }, backLink(), el("span", { class: "title" }, post.title));
  // What the parts of the page share.
  const page = { thread, bar, source, talk };
  page.split = createSplit(page);
  if ("kept" in data) bar.append(keepButton(Object.assign(post, { kept: data.kept }), { className: "tool pic" }));
  bar.append(page.split.buttons, nextLink());
  document.body.append(bar, page.split.element);

  const own = ownSource(page);
  const column = el("div", { class: "talk-inner" });
  const comments = data.story?.length ? storyComments(thread) : commentSection(thread);
  let sources = sourceSwitch(page, own);
  column.append(...columnParts(page, own, sources, comments));
  talk.append(column);
  document.addEventListener("storychanged", () => {
    const listen = column.querySelector(".pp-listen");
    sources?.close();
    sources = sourceSwitch(page, own);
    column.replaceChildren(...columnParts(page, own, sources, comments));
    if (listen) column.querySelector(".pp-meta").append(listen);
    page.split.apply();
  });

  page.split.apply();
  talk.addEventListener("scroll", () => bar.classList.toggle("scrolled", talk.scrollTop > 120), { passive: true });
  answerJumper(talk);
  const takeKeys = () => { if (document.activeElement === document.body) talk.focus({ preventScroll: true }); };
  takeKeys(); // so Space and the arrow keys scroll the comments, from the start and after a click elsewhere
  document.addEventListener("keydown", takeKeys, { capture: true });
  document.addEventListener("keydown", (e) => {
    if (e.key === "k" && !e.ctrlKey && !e.metaKey && !e.altKey && e.target.tagName !== "INPUT" && !document.querySelector(".lb")) bar.querySelector(".keep")?.click();
  });
  document.documentElement.style.setProperty("--map-top", (talk.getBoundingClientRect().top + 6) + "px");
  threadMap(talk);
}

/** The column, top to bottom. */
function columnParts(page, own, sources, comments) {
  const { thread } = page;
  const card = postCard(thread, { media: thread.post.kind !== "image", story: storyHeader(thread), row: sources?.row });
  return [
    card,
    similarLine(),
    own.inline,
    sources?.inline,
    own.card,
    own.columnPicture,
    data.kept_copy ? keptNote() : data.saved_at ? savedNote() : "",
    comments,
  ].filter(Boolean);
}

function savedNote() {
  return el("div", { class: "saved-note" },
    `This is the copy saved ${ago(data.saved_at)}. The post did not load just now: ${data.saved_because}.`);
}

function keptNote() {
  const { at, is_gone } = data.kept_copy;
  const day = new Date(at).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" });
  return el("div", { class: "saved-note" }, is_gone ? `Reddit no longer has this post. This is your copy of ${day}.` : `Your copy of ${day}.`);
}

/** Whether the reader came from the page of kept posts, and goes back there. */
const cameFromKept = () => document.referrer !== "" && new URL(document.referrer).pathname === "/kept";

function backLink() {
  if (cameFromKept()) return el("a", { class: "th-back", href: "/kept", onclick: goBackToList }, "‹ Kept");
  return el("a", { class: "th-back", href: "/", onclick: goBackToList }, data.left === undefined ? "‹ All posts" : `‹ All posts · ${data.left} left`);
}

function nextLink() {
  if (!data.next || cameFromKept()) return "";
  return el("a", { class: "tool next-post", href: "/posts/" + data.next.id, title: data.next.title },
    el("span", { class: "np-title" }, data.next.title), " ›");
}
