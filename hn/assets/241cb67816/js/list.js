// The list page: the top stories, a section per topic and Popular, with what the reader chose to happen to read posts.

import { data, el, mastMark, pictureStyle, renew, setTabIcon, topicOf, topics, until } from "./dom.js";
import { cogIcon, sign } from "./icons.js";
import { isAskingDay, lastLine } from "./last-line.js";
import { COFFEE } from "./links.js";
import { postRow } from "./list-row.js";
import { getJson, post as send } from "./requests.js";
import { sessionPart, wantsSession } from "./session.js";

const ASK_LOADING_MS = 5000;
const ASK_ERROR_MS = 30000;
const ASK_CHANGES_MS = 10000;
const ASK_PICTURES_MS = 7000;

export function listPage() {
  draw();
  // Back from a post, the browser shows this page as it was left, from its memory or its disk.
  const isReturn = performance.getEntriesByType("navigation")[0]?.type === "back_forward";
  // Safari forgets the place of a page that it has to load again.
  addEventListener("pagehide", () => history.replaceState({ ...history.state, top: scrollY }, ""));
  if (isReturn && history.state?.top) scrollTo({ top: history.state.top, behavior: "instant" });
  addEventListener("pageshow", (event) => { if (event.persisted || isReturn) update(); });
  // Settings changed in another tab, or a post was opened there.
  document.addEventListener("mediaclosed", () => {
    if (!isHeld || isWatching()) return;
    isHeld = false;
    update();
  });
  addEventListener("storage", ({ key }) => {
    if (key === "settings-changed" || key === "post-opened") update();
    if (key === "tab-count" && document.querySelector(".left-said")) showLeft();
  });
}

let isHeld = false;

/** Whether a picture or video is open in the list, which a new drawing would close. The update then waits until it is closed. */
function isWatching() {
  const isOpen = !!document.querySelector(".row.open");
  isHeld ||= isOpen;
  return isOpen;
}

/** Bring a list that was left a while ago up to date, touching as little as possible. */
async function update() {
  const fresh = isWatching() ? null : await getJson("/hn/list.json");
  if (!fresh || fresh.loading || isWatching()) return;
  const same = (part) => JSON.stringify(part(fresh)) === JSON.stringify(part(data));
  const justRead = fresh.posts.filter((post) => post.how && rowOf(post));
  const staysInPlace = ["thin", "gray", "same"].includes(fresh.read_style);
  if (!staysInPlace) await Promise.all(justRead.map((post) => fold(rowOf(post))));
  if (data.loading || !staysInPlace || !same((list) => [list.read_style, list.topics, list.note, list.is_fetching, !list.kept_n, list.posts.map((post) => [post.id, post.kept])])) return redraw(fresh);
  justRead.forEach(shrink);
  renew(fresh);
  showLeft();
}

/** The row of a post the page still shows as unread, unless its picture or video is open. */
const rowOf = (post) => document.querySelector(`.row[data-id="${post.id}"]:not(.read, .open)`);

/** A row closes before the list is drawn without it. A tab in the background does not wait for that. */
async function fold(row) {
  const motion = document.hidden || moves(row, [{ height: `${row.offsetHeight}px`, overflow: "hidden" }, { height: 0, opacity: 0, overflow: "hidden" }], { duration: 260, easing: "ease-in", fill: "forwards" });
  await motion.finished;
}

/** A post read since the page was drawn becomes a thin line or gray. */
function shrink(post) {
  const row = rowOf(post);
  const height = row.offsetHeight;
  const small = postRow({ ...post, t: topicOf(post.sub) }, row.classList.contains("big"));
  row.replaceWith(small);
  moves(small, [{ height: `${height}px` }, { height: `${small.offsetHeight}px` }]);
}

/** How many posts are left, on the tab and for screen readers. With none left the list says so at its end. */
function showLeft(page = document) {
  const unread = data.posts.filter((post) => !post.how).length;
  const said = page.querySelector(".left-said");
  said.textContent = unread ? `${unread} to read` : "All read";
  setTabIcon(unread);
  const isOver = !unread && !data.no_subs;
  const end = page.querySelector(".list-end");
  if (isOver !== !!end.childElementCount) end.replaceChildren(...isOver ? [theEnd()] : []);
}

/** Both lists stand in the page for a moment, so it keeps its place. An open fold of read posts stays open, and where it was. */
function redraw(fresh) {
  const old = document.querySelector("main");
  const oldFold = old.querySelector(".sunk[open]");
  const top = oldFold?.getBoundingClientRect().top;
  renew(fresh);
  draw();
  old.remove();
  const fold = oldFold && document.querySelector(".sunk");
  if (!fold) return;
  fold.open = true;
  if (top < innerHeight) scrollBy({ top: fold.getBoundingClientRect().top - top, behavior: "instant" });
}

const BOUNCE = { duration: 380, easing: "cubic-bezier(.3, 1.5, .5, 1)" };
const moves = (node, frames, options) => matchMedia("(prefers-reduced-motion: reduce)").matches || node.animate(frames, { ...BOUNCE, ...options });

function draw() {
  const wrap = el("main", { class: "home-wrap" });
  document.body.append(wrap);
  if (data.loading) return waiting(wrap);
  const posts = data.posts.map((post) => ({ ...post, t: topicOf(post.sub) }));
  const unread = posts.filter((post) => !post.how);
  const end = el("div", { class: "list-end" });
  wrap.append(head(), end, el("p", { class: "left-said", role: "status" }));
  showLeft(wrap); // the page before this one may still stand
  wrap.addEventListener("listchanged", async ({ detail }) => {
    redraw(await getJson("/hn/list.json") || {});
    document.querySelector(`.row[data-id="${detail.id}"] a`)?.focus({ preventScroll: true }); // the button is gone
  });
  wrap.addEventListener("postread", ({ detail: { id, how } }) => {
    const post = data.posts.find((other) => other.id === id);
    if (post) {
      post.how = how;
      if (post.lead) data.top_ids = how ? [...data.top_ids, id] : data.top_ids.filter((other) => other !== id); // it keeps its place at the top
    }
    showLeft();
    if (end.childElementCount) renewEnd(end);
  });
  wrap.addEventListener("postkept", ({ detail: { id, isKept } }) => {
    data.kept_n += isKept ? 1 : -1;
    const post = data.posts.find((other) => other.id === id);
    if (post) post.kept = isKept;
    wrap.querySelector(".kept-link").hidden = !data.kept_n;
  });
  if (data.note) end.before(troubleNote());
  if (data.is_fetching) {
    end.before(el("p", { class: "muted fetching", role: "status" }, "Getting posts for what you changed…"));
    awaitPosts(wrap);
  }

  const shown = data.read_style === "sink" ? unread : posts;
  if (data.no_subs) end.before(noSubs());
  // The server marks the leads; a read one that held a top place stays there.
  const leads = shown.filter((post) => (post.how ? data.top_ids.includes(post.id) : post.lead));
  if (leads.length) end.before(leadSection(leads));
  awaitPictures(wrap);
  end.before(...topicSections(shown, leads));
  const popular = shown.filter((post) => post.popular && !leads.includes(post));
  if (popular.length) end.before(popularSection(popular));
  const more = shown.filter((post) => post.more && !leads.includes(post));
  if (more.length) end.before(moreSection(more));
  const sunk = data.read_style === "sink" ? posts.filter((post) => post.how) : [];
  if (sunk.length) end.after(sunkSection(sunk));
}

/** No first list yet, because Reddit refuses: ask for a session. */
function askForSession(wrap) {
  wrap.append(head(),
    el("section", { class: "welcome" }, el("h2", {}, data.session.missing ? "Reddit asks for a login" : "Reddit does not let us in yet"),
      data.session.missing ? "" : el("p", { class: "notice" }, data.error),
      ...sessionPart(async () => redraw(await getJson("/hn/list.json") || {}))));
  askAgain(wrap, ASK_ERROR_MS); // Reddit may let us in again by itself
}

/** Look every `pause` ms whether something changed, and draw that. A session being typed is left alone. */
function askAgain(wrap, pause) {
  setTimeout(async () => {
    const fresh = await getJson("/hn/list.json");
    if (!wrap.isConnected) return;
    const state = (list) => JSON.stringify([list.loading, list.error, list.session]);
    if (fresh && state(fresh) !== state(data) && !wrap.querySelector("input")?.value) redraw(fresh);
    else askAgain(wrap, pause);
  }, pause);
}

/** The reader follows another sub, say: look until its posts are here. */
function awaitPosts(wrap) {
  setTimeout(async () => {
    const fresh = await getJson("/hn/list.json");
    if (!wrap.isConnected) return;
    if (!fresh || fresh.is_fetching) awaitPosts(wrap);
    else update();
  }, ASK_CHANGES_MS);
}

/** The large picture of a new top story comes with its article, some seconds after the post itself. Until then a small one stands in, or none. */
function awaitPictures(wrap) {
  const waiting = new Set(data.posts.filter((post) => post.lead && (post.pic || post.link) && !post.large_pic).map((post) => post.id));
  const look = (tries) => {
    if (!waiting.size || !tries) return;
    setTimeout(async () => {
      const fresh = await getJson("/hn/list.json");
      if (!wrap.isConnected) return;
      for (const post of fresh?.posts || []) {
        if (!post.large_pic || !waiting.delete(post.id)) continue;
        const row = wrap.querySelector(`.row.big[data-id="${post.id}"]:not(.read, .open)`);
        const hero = row?.querySelector(".hero-pic");
        if (hero) hero.style = pictureStyle(post.large_pic, post.pic);
        else row?.replaceWith(postRow({ ...post, t: topicOf(post.sub) }, true));
      }
      look(tries - 1);
    }, ASK_PICTURES_MS);
  };
  look(6);
}

/** Before the first posts: wait for the fetch. */
function waiting(wrap) {
  if (data.error && wantsSession()) return askForSession(wrap);
  wrap.append(head(),
    el("section", { class: "finished" }, el("div", { class: "fin-rule" }),
      el("h2", {}, data.error ? "Your posts are not here yet." : "Getting your first posts…"),
      data.error ? el("p", { class: "notice" }, el("code", {}, data.error)) : "",
      el("p", { class: "muted" }, data.error ? "It tries again by itself, and they show up here." : "This takes a minute. They show up here.")));
  askAgain(wrap, data.error ? ASK_ERROR_MS : ASK_LOADING_MS);
}

function troubleNote() {
  return el("p", { class: "notice trouble" }, data.note, " ",
    wantsSession() ? el("a", { href: "/hn/settings#reddit-and-backup" }, data.session.missing ? "Add a Reddit login" : "Check the Reddit login") : "");
}

function masthead() {
  // Some browsers hide the time zone, so the server's date wins when its owner set TZ. Noon, so no zone moves that date.
  const date = (data.today ? new Date(data.today + "T12:00:00") : new Date()).toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
  return el("div", { class: "masthead" }, el("div", { class: "kicker" }, date), el("h1", {}, el("a", { href: "/hn/", title: "Load the list again" }, mastMark(), data.name)), el("p", { class: "paper-says" }, "The last day on Hacker News, by comments, not points. New every morning."));
}

/** The way to the kept posts. It is there from the first one on. */
function keptLink() {
  return el("a", { class: "cog kept-link", href: "/kept", title: "Kept posts", "aria-label": "Kept posts", hidden: data.kept_n ? null : "" }, sign("keep"));
}

function head() {
  return el("header", { class: "home-head" }, masthead(),
    el("div", { class: "head-right" }, keptLink(), el("a", { class: "cog", href: "/hn/settings", title: "Settings", "aria-label": "Settings" }, cogIcon())));
}

/** What the end says as of now: the page may be hours old when its last post is read. */
async function renewEnd(end) {
  const fresh = await getJson("/hn/list.json");
  if (!fresh?.posts || !end.childElementCount || !end.isConnected) return;
  if (fresh.posts.some((post) => !post.how)) { // new ones came in meanwhile
    if (!isWatching()) redraw(fresh);
    return;
  }
  data.frees = fresh.frees;
  data.more = fresh.more;
  end.replaceChildren(theEnd());
}

/** The end of the list, and a button for a few more posts. */
function theEnd() {
  // A countdown, never a clock time: some browsers report UTC to pages.
  const next = "";
  const said = el("p", { class: "muted", role: "status" });
  const button = el("button", { class: "main-btn bring-more", onclick: async () => {
    button.disabled = true;
    const fresh = await send("/more", {});
    if (fresh.error) {
      button.disabled = false;
      said.textContent = fresh.error;
      return;
    }
    redraw(fresh);
    document.querySelectorAll(".topic.extra .row:not(.read)").forEach((row, i) => {
      row.classList.add("back");
      row.style.animationDelay = `${i * 90}ms`;
    });
    document.querySelector(".topic.extra .row:not(.read) .row-link")?.focus({ preventScroll: true });
  } }, ["", "Bring one more", "Bring two more", "Bring three more"][data.more]);
  return el("section", { class: "finished" }, mastMark(),
    el("h2", {}, data.posts.length ? "You’ve reached the end of Hacker News." : "Nothing worth reading right now."),
    data.posts.length ? el("p", { class: "last-line" }, lastLine(data.today)) : "",
    el("p", { class: "fin-next" }, next), data.more ? button : "", said,
    data.posts.length && false ? el("p", { class: "fin-ask muted" }, "Langosta never tells me that you got to the end. You can: ",
      el("a", { href: COFFEE, target: "_blank", rel: "noopener noreferrer" }, "buy me a coffee")) : "");
}

function noSubs() {
  return el("section", { class: "finished" }, el("div", { class: "fin-rule" }), el("h2", {}, "None of your subs is on."),
    el("p", { class: "muted" }, "Turn one on, or add one, in ", el("a", { class: "th-back", href: "/hn/settings" }, "Settings"), "."));
}

function leadSection(leads) {
  const rows = leads.flatMap((post, i) => (i ? [el("div", { class: "lead-rule" }), postRow(post, true)] : [postRow(post, true)]));
  return el("section", { class: "topic lead", style: `--c:${leads[0].t.color}` },
    el("h2", { class: "sec-label" }, leads.length > 1 ? "Top stories" : "Top story"), ...rows);
}

/** A section per topic. Posts arrive in display order, read ones included. */
function topicSections(shown, leads) {
  return data.order.map((key) => topics.find((topic) => topic.key === key)).filter(Boolean).flatMap((topic) => {
    const mine = shown.filter((post) => !leads.includes(post) && !post.popular && !post.more && post.topic === topic.key);
    if (!mine.length) return [];
    return [el("section", { class: "topic", style: `--c:${topic.color}` },
      el("h2", { class: "sec-label" }, topic.name),
      ...mine.map((post) => postRow(post)))];
  });
}

/** The read posts, folded away below everything else. */
function sunkSection(sunk) {
  return el("details", { class: "topic sunk", style: "--c:var(--muted)" },
    el("summary", {}, "Already read"),
    ...sunk.map((post) => postRow(post)));
}

/** What the button at the end brought, in the order it came. */
function moreSection(more) {
  return el("section", { class: "topic extra", style: "--c:var(--accent)" },
    el("h2", { class: "sec-label" }, "A few more"),
    ...more.map((post) => postRow(post)));
}

function popularSection(popular) {
  return el("section", { class: "topic popular", style: "--c:var(--muted)" },
    el("h2", { class: "sec-label" }, "Popular on Reddit"),
    ...popular.map((post) => postRow(post)));
}
