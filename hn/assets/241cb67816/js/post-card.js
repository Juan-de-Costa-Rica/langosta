// The post's card: who and when, the title, its text and media.

import { chip, commentsSaid, el, pressable, topicOf } from "./dom.js";
import { totalOf } from "./comments.js";
import { sign } from "./icons.js";
import { richText, plainText } from "./text.js";
import { videoPlayer } from "./video.js";
import { gifPicture, isGif } from "./gif.js";
import { lightbox } from "./lightbox.js";

// `media: false` leaves the picture or video to the caller. `story` ({subs, threads, comments})
// makes the line count every thread of a story; `row` is the story's row of posts.
export function postCard(thread, { media = true, story, row } = {}) {
  const post = thread.post;
  const topic = topicOf(post.sub);
  const toComments = el("a", { class: "pp-skip", href: "#comments", onclick: (e) => {
    e.preventDefault();
    const comments = document.querySelector(".cms");
    if (comments) comments.scrollIntoView({ behavior: "smooth", block: "start" });
  } }, `${commentsSaid(story ? story.comments : totalOf(thread))} ↓`);
  const kids = [
    el("div", { class: "pp-meta" }, ...(story ? storyFacts(post, story) : postFacts(post, topic)), el("a", { class: "on-hn", href: `https://news.ycombinator.com/item?id=${post.id}`, target: "_blank", rel: "noopener" }, "On Hacker News ↗"), toComments),
    el("h1", { class: "pp-title" + (post.title.length > 90 ? " long" : "") }, post.title),
    row || "",
  ];
  if (media) kids.push(cardMedia(post));
  if (post.body) kids.push(...cardText(post.body));
  if (post.kind === "text" && post.link) kids.push(linkedPost(post.link));
  return el("header", { class: "pp" }, ...kids);
}

function postFacts(post, topic) {
  return [chip(post, topic), post.flair ? el("span", { class: "pp-flair" }, post.flair) : "",
    el("span", { class: "pp-facts" }, `${post.author} · ${post.age} · ▲ ${post.score}`)];
}

/** A story is from all its subs, so no single author or score. The bar of subs names them. */
function storyFacts(post, story) {
  return [el("span", { class: "pp-facts" }, `${post.age} · ${story.threads} posts`)];
}

/** What a post about another post on Reddit links to. Our own server opens Reddit's addresses. */
function linkedPost(link) {
  const path = link.replace(/^https?:\/\/(\w+\.)?reddit\.com(?=\/)/, "");
  const sub = (path.match(/^\/(r\/\w+)\/comments\//) || [])[1];
  return el("p", { class: "pp-linked" }, el("a", { href: path }, `${sub ? `The post in ${sub}` : "What it links to"} →`));
}

function cardMedia(post) {
  if (post.video) return videoPlayer(post, post.id, { className: "pp-video" });
  if (!post.image) return "";
  if (isGif(post.image)) return gifPicture(post.image, { className: "pp-gif" });
  return el("figure", { class: "pp-image", ...pressable("The picture in full size", () => lightbox(post.image)) },
    el("img", { src: post.image, alt: "" }), el("figcaption", {}, sign("expand"), "Full size"));
}

/** A long text shows its first lines and "Read more". Opened, it can be folded again from any place in it. */
function cardText(html) {
  const body = richText("md pp-body", html);
  if (plainText(html).length <= 700) return [body];
  const button = el("button", { class: "more", onclick: () => setOpen(body.classList.contains("clamp")) });
  function setOpen(open) {
    body.classList.toggle("clamp", !open);
    button.setAttribute("aria-expanded", String(open));
    button.setAttribute("aria-label", open ? "Fold" : "Read more");
    button.replaceChildren(open ? "" : "Read more", sign("down"));
    if (!open) button.closest(".pp")?.scrollIntoView({ block: "nearest" });
  }
  setOpen(false);
  return [body, button];
}
