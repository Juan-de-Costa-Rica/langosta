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
import { goBackToList } from "./way-back.js";

export function postPage() {
  const thread = { kind: data.post.kind, post: data.post, comments: data.comments };
  const post = thread.post;
  setTabIcon(data.left);

  const source = el("div", { class: "src" }, el("div", { class: "src-inner" }));
  const talk = el("div", { class: "talk" });
  const bar = el("div", { class: "bar" }, backLink(), el("span", { class: "title" }, post.title));
  // What the parts of the page share.
  const page = { thread, bar, source, talk };
  page.split = createSplit(page);
  bar.append(page.split.buttons, nextLink());
  document.body.append(bar, page.split.element);

  const own = ownSource(page);
  const sources = sourceSwitch(page, own);
  talk.append(el("div", { class: "talk-inner" }, ...columnParts(page, own, sources)));

  page.split.apply();
  talk.addEventListener("scroll", () => bar.classList.toggle("scrolled", talk.scrollTop > 120), { passive: true });
  answerJumper();
  document.documentElement.style.setProperty("--map-top", (talk.getBoundingClientRect().top + 6) + "px");
  threadMap(talk);
}

/** The column, top to bottom. */
function columnParts(page, own, sources) {
  const { thread } = page;
  const card = postCard(thread, { media: thread.post.kind !== "image", story: storyHeader(thread), row: sources?.row });
  return [
    card,
    similarLine(),
    own.inline,
    sources?.inline,
    own.card,
    own.columnPicture,
    data.saved_at ? savedNote() : "",
    data.story && data.story.length ? storyComments(thread) : commentSection(thread),
  ].filter(Boolean);
}

function savedNote() {
  return el("div", { class: "saved-note" },
    `Reddit is blocking right now. These are the comments as saved ${ago(data.saved_at)}.`);
}

function backLink() {
  return el("a", { class: "th-back", href: "/", onclick: goBackToList }, data.left === undefined ? "‹ All posts" : `‹ All posts · ${data.left} left`);
}

function nextLink() {
  if (!data.next) return "";
  return el("a", { class: "tool next-post", href: "/posts/" + data.next.id, title: data.next.title },
    el("span", { class: "np-title" }, data.next.title), " ›");
}
