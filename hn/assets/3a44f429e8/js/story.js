// A story told in several subs: its colors, the other threads, and what the post card says.

import { data, el, topicOf } from "./dom.js";
import { totalOf } from "./comments.js";
import { local } from "./storage.js";
import { storyPalette } from "./story-colors.js";

let colorOrder = null;  // kept, so a sub that leaves the story changes no other color

/** One color per sub: this post's sub first, then the others busiest first. A story told in one sub has the color of its topic. */
export function storyColor(sub) {
  colorOrder ||= subsByTalk();
  const i = colorOrder.indexOf(sub.toLowerCase());
  if (i === 0 && colorOrder.length === 1) return topicOf(sub).color;
  return storyPalette[Math.max(0, i) % storyPalette.length];
}

function subsByTalk() {
  const totals = new Map();
  for (const other of data.story || []) {
    const name = other.sub.toLowerCase();
    totals.set(name, (totals.get(name) || 0) + Number(other.comments_n || 0));
  }
  const own = data.post.sub.toLowerCase();
  return [own, ...[...totals.keys()].filter((name) => name !== own).sort((a, b) => totals.get(b) - totals.get(a))];
}

/** {subs: [{sub, color}], threads, comments} for the card of a story, else null. */
export function storyHeader(thread) {
  if (!data.story || !data.story.length) return null;
  const all = [data.post, ...data.story];
  const others = data.story.reduce((total, post) => total + Number(post.comments_n || 0), 0);
  return { subs: subsOf(all), threads: all.length, comments: totalOf(thread) + others };
}

/** [{sub, color}] of these posts of the story, each sub once, in the order of their colors. */
export function subsOf(posts) {
  const subs = [];
  for (const post of posts) {
    if (!subs.some((known) => known.sub.toLowerCase() === post.sub.toLowerCase())) subs.push({ sub: post.sub, color: storyColor(post.sub) });
  }
  return subs.sort((a, b) => storyPalette.indexOf(a.color) - storyPalette.indexOf(b.color));
}

const loaded = new Map();

/** A post's comments.json, loaded once per page; a failed load can be tried again. */
export function storyThread(id) {
  if (!loaded.has(id)) {
    loaded.set(id, fetch(`/hn/posts/${id}/comments.json`).then(async (response) => {
      const thread = await response.json();
      if (!response.ok) throw new Error(thread.error || response.statusText);
      return thread;
    }));
    loaded.get(id).catch(() => loaded.delete(id));
  }
  return loaded.get(id);
}

/**
 * Takes posts of one source that are different news out of the story, after asking. "" for this page's own post.
 * The page hears "storychanged" and draws what is left.
 */
export function splitButton(...posts) {
  const [post] = posts;
  if (post.own || post.id === data.post.id) return "";
  return el("button", { class: "tool apart-btn", title: "Take this post out of the story", onclick: async (e) => {
    e.stopPropagation();
    const question = posts.length > 1
      ? `Are these ${posts.length} posts about different news? They leave this story and come back to your list as their own posts.`
      : `Is r/${post.sub}'s post about different news? It leaves this story and comes back to your list as its own post.`;
    if (!confirm(question)) return;
    const responses = await Promise.all(posts.map(({ id }) => fetch(`/hn/posts/${id}/split`, { method: "POST" }).catch(() => null)));
    const gone = posts.filter((_, i) => responses[i]?.ok).map(({ id }) => id);
    if (gone.length < posts.length) alert("Could not take it out of the story. Try again in a moment.");
    if (!gone.length) return;
    const stays = ({ id }) => !gone.includes(id);
    data.story = data.story?.filter(stays);
    data.also = data.also?.filter(stays);
    local.setItem("settings-changed", Date.now()); // a list in another tab gets the post back
    document.dispatchEvent(new CustomEvent("storychanged"));
  } }, "Not the same news");
}

/** With mixing off: the same news in other subs, each a link to its own page. */
export function similarLine() {
  if (!data.also || !data.also.length) return null;
  return el("div", { class: "also-line" }, el("span", { class: "muted" }, "Similar posts in"),
    ...data.also.map((other) => el("span", { class: "also-item" },
      el("a", { href: "/hn/posts/" + other.id, title: other.title, style: `--c:${storyColor(other.sub)}` }, "r/" + other.sub,
        el("span", { class: "muted" }, ` · ${other.comments_n.toLocaleString()} comments`)),
      splitButton(other))));
}
