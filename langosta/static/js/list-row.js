// One post in the list: title and facts, its picture, the media that opens under it, and skip. What a read one looks like is a choice on Settings.

import { chip, data, el, pictureStyle, until } from "./dom.js";
import { storyPalette } from "./story-colors.js";
import { lightbox } from "./lightbox.js";
import { local } from "./storage.js";
import { closePlayers, videoPlayer } from "./video.js";
import { youtubeOf, youtubePlayer } from "./youtube.js";

/** A row says so when its post leaves the list within this many hours. */
const LEAVING_SOON_HOURS = 3;

export function postRow(post, big) {
  // With "same" only a skip shows: a click on the ✕ has to do something.
  if (post.how && (["thin", "sink"].includes(data.read_style) || (post.how === "skip" && data.read_style === "same"))) return thinRow(post);
  const expando = el("div", { class: "expando" });
  const isVideo = post.video || post.poster || youtubeOf(post.link);
  let thumb = "";
  if (post.media) {
    thumb = el("button", { class: "th" + (post.pic ? "" : " none"), title: "Show it here", "aria-label": isVideo ? "Play the video here" : "Show the picture here", style: pictureStyle(post.pic),
      onclick: () => toggleMedia(post, row, expando) }, el("span", { class: "th-badge" }, isVideo ? "▶" : "⤢"));
  } else if (post.pic) {
    thumb = el("a", { class: "th", href: "/posts/" + post.id, style: pictureStyle(post.pic) });
  }
  const hero = big && post.pic ? heroPicture(post, () => toggleMedia(post, row, expando)) : "";
  const classes = ["row", post.how && "read", post.how && data.read_style === "gray" && "gray", big && "big", big && post.title.length > 120 && "long", !thumb && "no-th", hero && "has-hero"];
  const row = el("div", { class: classes.filter(Boolean).join(" "), "data-id": post.id },
    hero,
    rowLink(post),
    thumb,
    skipButton(post, () => skip(post, row)),
    expando);
  return row;
}

/** The ✕, or for a read post what can be undone, else the room it took. */
function skipButton(post, onclick) {
  if (post.how) return post.how === "skip" ? undoButton(post) : el("span", { class: "skip gone", "aria-hidden": "true" }, "✕");
  return el("button", { class: "skip", title: "Skip: drop it from the list without opening", "aria-label": "Skip this post", onclick }, "✕");
}

function undoButton(post) {
  const undo = el("button", { class: "thin-undo", "aria-label": `Undo the skip of ${post.title}`, onclick: async () => {
    if (await unskip(post)) undo.dispatchEvent(new CustomEvent("listchanged", { bubbles: true }));
  } }, "Undo");
  return undo;
}

/** A post already read or skipped, as one line. */
function thinRow(post) {
  const isSkip = post.how === "skip";
  return el("div", { class: "row read thin", "data-id": post.id },
    el("a", { class: "thin-link", href: "/posts/" + post.id, title: leavesTitle(post) },
      el("span", { class: "thin-mark", role: "img", "aria-label": isSkip ? "Skipped" : "Read" }, isSkip ? "✕" : "✓"),
      el("span", { class: "row-title" }, post.title),
      chip(post, post.t)),
    isSkip ? undoButton(post) : "");
}

/** Make a skipped post unread again; whether that worked. */
async function unskip(post) {
  const response = await fetch(`/posts/${post.id}/unskip`, { method: "POST" }).catch(() => null);
  return !!response?.ok;
}

function heroPicture(post, expand) {
  return el(post.media ? "button" : "a", { class: "hero-pic", style: pictureStyle(post.large_pic, post.pic),
    href: post.media ? null : "/posts/" + post.id, onclick: post.media ? expand : null, "aria-label": "Picture" });
}

/** The title and the line of facts. A story told in several threads gets a dot per sub and per other source. */
function rowLink(post) {
  const subs = post.also_threads ? [post.sub, ...(post.also || [])] : [post.sub];
  const colorOf = (sub) => storyPalette[Math.max(0, subs.indexOf(sub)) % storyPalette.length];
  const dot = (sub) => el("i", { style: `--c:${colorOf(sub)}` });
  const sources = subs.length > 1 ? post.also_src || [] : [];  // from one sub, the dots would all look the same
  const label = subs.length > 1
    ? el("span", { class: "chip stackchip", title: "Comments from " + subs.map((sub) => "r/" + sub).join(", ") },
      el("span", { class: "dots" }, ...subs.map(dot)), `${post.sub} +${subs.length - 1}`)
    : chip(post, post.t);
  const comments = post.also_threads
    ? `${((Number(post.comments_n) || 0) + (post.also_n || 0)).toLocaleString()} comments`
    : `${post.comments || 0} comments`;
  const sourceDots = sources.length
    ? el("span", { class: "tdots", title: "More sources: " + sources.map((source) => `${source.domain} (r/${source.sub})`).join(", ") },
      ...sources.map((source) => dot(source.sub)))
    : "";
  return el("a", { class: "row-link", href: "/posts/" + post.id },
    el("span", { class: "row-title" }, post.title, sourceDots),
    el("span", { class: "row-meta" }, label, el("span", { title: leavesTitle(post) }, post.age.replace(" ago", "")),
      leavesSoon(post),
      post.domain && !/^(self\.|gallery$)/.test(post.domain) ? el("span", {}, post.domain) : "",
      post.flair ? el("span", { class: "pp-flair" }, post.flair) : "",
      el("span", { class: "talk" }, post.why?.endsWith("comments") ? "" : el("span", {}, comments), post.why ? el("span", { class: "why" }, post.why) : "")));
}

/** A countdown to when the post leaves the list, or a read one frees its place; "" if it does not. */
function leavesTitle(post) {
  if (!post.leaves) return "";
  return (post.how && !post.more ? "Frees its place in " : "Leaves the list in ") + until(post.leaves);
}

function leavesSoon(post) {
  if (post.how || !post.leaves || new Date(post.leaves) - Date.now() > LEAVING_SOON_HOURS * 3600e3) return "";
  return el("span", { class: "soon", title: leavesTitle(post) }, `${until(post.leaves)} left`);
}

/** What the page counts the post as from now on: "open", "skip", or "" for unread. */
function tellRead(post, row, how) {
  row.dispatchEvent(new CustomEvent("postread", { bubbles: true, detail: { id: post.id, how } }));
  local.setItem("post-opened", `${post.id} ${Date.now()}`); // a list in another tab hears of it
}

async function skip(post, row) {
  row.classList.add("leaving");
  const response = await fetch(`/posts/${post.id}/skip`, { method: "POST" }).catch(() => null);
  if (!response?.ok) return row.classList.remove("leaving");
  const before = row.classList.contains("seen") ? "open" : "";
  tellRead(post, row, before || "skip");
  // No reload, so the offers to undo it and to turn the sub off stay put.
  setTimeout(() => {
    const line = skippedLine(post, row, before);
    row.replaceWith(line);
    if (!row.classList.contains("open")) return;
    row.classList.remove("open");
    closeMedia(row.querySelector(".expando"), line);
  }, 180);
}

/** What a skipped row becomes: a slim line that offers to bring `row` back, or to turn the sub off. */
function skippedLine(post, row, before) {
  const line = el("div", { class: "row skipped-line" });
  const mute = el("button", { class: "tool", onclick: async () => {
    const response = await fetch(`/subs/${post.sub}/off`, { method: "POST" });
    const said = response.ok ? `r/${post.sub} is off. Its posts leave the list on the next visit. ` : "Could not turn it off. ";
    line.replaceChildren(el("span", { class: "muted" }, said), el("a", { href: "/settings" }, "Settings"));
  } }, `Mute r/${post.sub}`);
  const undo = el("button", { class: "tool", onclick: async () => {
    if (!await unskip(post)) return undo.replaceWith(el("span", { class: "muted" }, "Could not undo it."));
    row.classList.replace("leaving", "back");
    line.replaceWith(row);
    tellRead(post, row, before);
    row.querySelector(".skip").focus();
  } }, "Undo");
  const title = post.title.length > 70 ? `${post.title.slice(0, 70)}…` : post.title;
  line.append(el("span", { class: "muted" }, `Skipped: ${title}`), undo, post.popular ? "" : mute);
  return line;
}

/** Open or close the post's picture, gallery or video under its row. */
async function toggleMedia(post, row, expando) {
  if (row.classList.toggle("open")) {
    if (!expando.childElementCount) await loadMedia(post, row, expando);
    row.classList.add("seen");
  } else {
    closeMedia(expando, row);
  }
}

/** Empty `expando` and tell the list, by way of `row`. */
function closeMedia(expando, row) {
  closePlayers(expando);
  expando.replaceChildren();
  row.dispatchEvent(new CustomEvent("mediaclosed", { bubbles: true }));
}

async function loadMedia(post, row, expando) {
  const page = "/posts/" + post.id;
  expando.append(el("div", { class: "muted" }, "Loading…"));
  try {
    const media = await (await fetch(`${page}/media.json`)).json();
    if (media.error) throw new Error(media.error);
    tellRead(post, row, "open");
    if (!row.classList.contains("open")) return; // closed again while it loaded
    const parts = mediaElements(post, media);
    if (!parts.length) { location.href = page; return; }
    expando.replaceChildren(...parts, el("a", { class: "exp-go", href: page }, `${post.comments || 0} comments →`));
  } catch {
    expando.replaceChildren(el("div", { class: "muted" }, "Could not load it here. "), el("a", { class: "exp-go", href: page }, "Open the post →"));
  }
}

function mediaElements(post, media) {
  if (media.video) return [videoPlayer(media, post.id, { play: true })];
  let pictures = media.image ? [media.image] : [];
  if (media.gallery && media.gallery.length) pictures = media.gallery;
  // A YouTube post plays at once: the click on its ▶ asked for it.
  const youtube = youtubeOf(media.link || post.link);
  if (youtube && !pictures.length) return [youtubePlayer(youtube)];
  return pictures.map((url) => el("img", { src: url, alt: "", onclick: () => lightbox(url) }));
}
