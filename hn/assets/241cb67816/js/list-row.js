// One post in the list: title and facts, its picture, the media that opens under it, and skip. What a read one looks like is a choice on Settings.

import { chip, commentsSaid, data, el, pictureStyle, until } from "./dom.js";
import { sign } from "./icons.js";
import { picture } from "./gif.js";
import { keepButton } from "./keep.js";
import { local } from "./storage.js";
import { closePlayers, videoPlayer } from "./video.js";
import { leadsToFile, outsideFrame, outsidePlayer } from "./outside-players.js";

/** A row says so when its post leaves the list within this many hours. */
const LEAVING_SOON_HOURS = 3;

export function postRow(post, big) {
  // With "same" only a skip shows: a click on the ✕ has to do something.
  if (post.how && (["thin", "sink"].includes(data.read_style) || (post.how === "skip" && data.read_style === "same"))) return thinRow(post);
  const expando = el("div", { class: "expando" });
  const outside = outsidePlayer(post.link);
  const isVideo = post.video || post.poster || outside || leadsToFile(post.link);
  let thumb = "";
  if (post.media && !outside?.refused) {
    thumb = el("button", { class: "th" + (post.pic ? "" : " none"), title: "Show it here", "aria-label": post.gif ? "Play the GIF here" : isVideo ? "Play the video here" : "Show the picture here", style: pictureStyle(post.pic),
      onclick: () => toggleMedia(post, row, expando) }, el("span", { class: "th-badge" }, post.gif ? "GIF" : sign(isVideo ? "play" : "expand")));
  } else if (post.pic) {
    thumb = el("a", { class: "th", href: "/hn/posts/" + post.id, style: pictureStyle(post.pic) });
  }
  const hero = big && post.pic ? heroPicture(post, () => toggleMedia(post, row, expando)) : "";
  const classes = ["row", post.how && "read", post.how && data.read_style === "gray" && "gray", big && "big", big && post.title.length > 120 && "long", hero && "has-hero", post.kept && "is-kept"];
  const row = el("div", { class: classes.filter(Boolean).join(" "), "data-id": post.id },
    hero,
    rowLink(post),
    thumb,
    skipButton(post, () => skip(post, row)),
    data.kept_n === undefined ? "" : keepButton(post, { onchange: (isKept) => {
      row.classList.toggle("is-kept", isKept);
      row.dispatchEvent(new CustomEvent("postkept", { bubbles: true, detail: { id: post.id, isKept } }));
    } }),
    expando);
  return row;
}

/** The ✕, or what became of the post: a skip says so and can be undone, a read one keeps the room. */
function skipButton(post, onclick) {
  if (post.how === "skip") return el("span", { class: "was-skipped" }, "Skipped", undoButton(post));
  if (post.how) return el("span", { class: "skip gone", "aria-hidden": "true" }, sign("close"));
  return el("button", { class: "skip", title: "Skip: drop it from the list without opening", "aria-label": "Skip this post", onclick }, sign("close"));
}

function undoButton(post) {
  const undo = el("button", { class: "thin-undo", "aria-label": `Undo the skip of ${post.title}`, onclick: async () => {
    if (await unskip(post)) undo.dispatchEvent(new CustomEvent("listchanged", { bubbles: true, detail: { id: post.id } }));
  } }, "Undo");
  return undo;
}

/** A post already read or skipped, as one line. */
function thinRow(post) {
  const isSkip = post.how === "skip";
  return el("div", { class: "row read thin", "data-id": post.id },
    el("a", { class: "thin-link", href: "/hn/posts/" + post.id, title: leavesTitle(post) },
      el("span", { class: "thin-mark", role: "img", "aria-label": isSkip ? "Skipped" : "Read" }, sign(isSkip ? "close" : "check")),
      el("span", { class: "row-title" }, post.title),
      post.kept ? keptMark() : "",
      chip(post, post.t)),
    isSkip ? undoButton(post) : "");
}

/** Make a skipped post unread again; whether that worked. */
async function unskip(post) {
  const response = await fetch(`/hn/posts/${post.id}/unskip`, { method: "POST" }).catch(() => null);
  return !!response?.ok;
}

function heroPicture(post, expand) {
  return el(post.media ? "button" : "a", { class: "hero-pic", style: pictureStyle(post.large_pic, post.pic),
    href: post.media ? null : "/hn/posts/" + post.id, onclick: post.media ? expand : null, "aria-label": "Picture" });
}

/** The title and the line of facts. A story told in several threads counts its other subs and sites. */
function rowLink(post) {
  const subs = post.also_threads ? [post.sub, ...(post.also || [])] : [post.sub];
  // The other sites this story is told on.
  const sites = new Set((subs.length > 1 && post.also_src || []).map(({ domain }) => domain).filter((domain) => domain !== post.domain));
  const label = chip(post, post.t);
  if (subs.length > 1) {
    label.append(` +${subs.length - 1}`);
    label.title = "Comments from " + subs.map((sub) => sub).join(", ");
  }
  const comments = post.also_threads
    ? commentsSaid((Number(post.comments_n) || 0) + (post.also_n || 0))
    : commentsSaid(post.comments);
  return el("a", { class: "row-link", href: "/hn/posts/" + post.id },
    el("span", { class: "row-title" }, post.title),
    el("span", { class: "row-meta" }, keptMark(), label, el("span", { title: leavesTitle(post) }, post.age.replace(" ago", "")),
      leavesSoon(post),
      post.domain && !/^(self\.|gallery$)/.test(post.domain) ? el("span", { class: "site", title: sites.size ? `Also on ${[...sites].join(", ")}` : null }, post.domain + (sites.size ? ` +${sites.size}` : "")) : "",
      post.flair ? el("span", { class: "pp-flair" }, post.flair) : "",
      el("span", { class: "talk" }, post.why?.endsWith("comments") ? "" : el("span", {}, comments), post.why ? el("span", { class: "why" }, post.why) : "")));
}

/** On a row that is kept. */
function keptMark() {
  return el("span", { class: "kept-mark", role: "img", "aria-label": "Kept" }, sign("keep"));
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
  const response = await fetch(`/hn/posts/${post.id}/skip`, { method: "POST" }).catch(() => null);
  if (!response?.ok) return row.classList.remove("leaving");
  const { offer_mute: offersMute } = await response.json().catch(() => ({}));
  const before = row.classList.contains("seen") ? "open" : "";
  tellRead(post, row, before || "skip");
  // No reload, so the offers to undo it and to turn the sub off stay put.
  setTimeout(() => {
    const line = skippedLine(post, row, before, offersMute);
    row.replaceWith(line);
    if (!row.classList.contains("open")) return;
    row.classList.remove("open");
    closeMedia(row.querySelector(".expando"), line);
  }, 180);
}

/** What a skipped row becomes: a slim line that offers to bring `row` back, and to turn off a sub that is skipped again and again. */
function skippedLine(post, row, before, offersMute) {
  const line = el("div", { class: "row skipped-line" });
  const mute = el("button", { class: "tool", onclick: async () => {
    const response = await fetch(`/hn/subs/${post.sub}/off`, { method: "POST" });
    const said = response.ok ? `r/${post.sub} is off. Its posts leave the list on the next visit. ` : "Could not turn it off. ";
    line.replaceChildren(el("span", { class: "muted" }, said), el("a", { href: "/hn/settings" }, "Settings"));
  } }, `Mute r/${post.sub}`);
  const undo = el("button", { class: "tool", onclick: async () => {
    if (!await unskip(post)) return undo.replaceWith(el("span", { class: "muted" }, "Could not undo it."));
    row.classList.replace("leaving", "back");
    line.replaceWith(row);
    tellRead(post, row, before);
    row.querySelector(".skip").focus();
  } }, "Undo");
  const title = post.title.length > 70 ? `${post.title.slice(0, 70)}…` : post.title;
  line.append(el("span", { class: "muted" }, `Skipped: ${title}`), undo, offersMute ? mute : "");
  return line;
}

/** Open or close the post's picture, gallery or video under its row. */
async function toggleMedia(post, row, expando) {
  const middle = row.clientHeight / 2;
  if (row.classList.toggle("open")) {
    row.style.setProperty("--middle", `${middle}px`); // the ✕ and the bookmark stay under the pointer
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
  const page = "/hn/posts/" + post.id;
  expando.append(el("div", { class: "muted" }, "Loading…"));
  try {
    const media = await (await fetch(`${page}/media.json`)).json();
    if (media.error) throw new Error(media.error);
    tellRead(post, row, "open");
    if (!row.classList.contains("open")) return; // closed again while it loaded
    const parts = mediaElements(post, media);
    if (!parts.length) throw new Error("nothing to show");
    expando.replaceChildren(...parts, el("a", { class: "exp-go", href: page }, `${commentsSaid(post.comments)} →`));
  } catch {
    expando.replaceChildren(el("div", { class: "muted" }, "Could not load it here. "), el("a", { class: "exp-go", href: page }, "Open the post →"));
  }
}

function mediaElements(post, media) {
  if (media.video) return [videoPlayer(media, post.id, { play: true })];
  let pictures = media.image ? [media.image] : [];
  if (media.gallery && media.gallery.length) pictures = media.gallery;
  // An outside player starts at once: the click on its ▶ asked for it.
  const outside = outsidePlayer(media.link || post.link);
  if (outside?.src && !pictures.length) return [outsideFrame(outside)];
  return pictures.map((url) => picture(url, "", { play: pictures.length === 1 }));
}
