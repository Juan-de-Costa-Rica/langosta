// The list page: the top stories, a section per topic, Popular, and the posts already read.

import { chip, data, el, mastMark, renew, setTabIcon, topicOf, topics, until } from "./dom.js";
import { postRow } from "./list-row.js";
import { getJson } from "./requests.js";
import { sessionPart, wantsSession } from "./session.js";
import { local } from "./storage.js";

const ASK_LOADING_MS = 5000;
const ASK_ERROR_MS = 30000;

export function listPage() {
  draw();
  // Back from a post, the browser shows this page as it was left, from its memory or its disk.
  const isReturn = performance.getEntriesByType("navigation")[0]?.type === "back_forward";
  addEventListener("pageshow", (event) => { if (event.persisted || isReturn) update(); });
}

/** Bring a list that was left a while ago up to date, touching as little as possible. */
async function update() {
  const fresh = await getJson("/list.json");
  if (!fresh || fresh.loading) return;
  const same = (part) => JSON.stringify(part(fresh)) === JSON.stringify(part(data));
  if (data.loading || !isGray() || !drawnGray || !same((list) => [list.topics, list.note, list.posts.map((post) => post.id)])) return redraw(fresh);
  for (const post of fresh.posts.filter((other) => other.how)) document.querySelector(`.row[data-id="${post.id}"]`)?.classList.add("read");
  for (const section of document.querySelectorAll(".topic[data-counts]")) countIn(section).textContent = ` · ${section.querySelectorAll(".row:not(.read, .skipped-line)").length}`;
  const unread = fresh.posts.filter((post) => !post.how).length;
  document.querySelector(".left-pill").textContent = `${unread} to read`;
  setTabIcon(unread);
}

/** Both lists stand in the page for a moment, so it keeps its place. */
function redraw(fresh) {
  const old = document.querySelector("main");
  renew(fresh);
  draw();
  old.remove();
}

let drawnGray = true;
const countIn = (section) => section.querySelector(".sec-label .muted");
/** Read posts stay gray in their place, or move to a shelf at the bottom (Settings). */
const isGray = () => local.getItem("readStyle") !== "move";

function draw() {
  const wrap = el("main", { class: "home-wrap" });
  document.body.append(wrap);
  if (data.loading) return waiting(wrap);
  const posts = data.posts.map((post) => ({ ...post, t: topicOf(post.sub) }));
  const unread = posts.filter((post) => !post.how);
  const read = posts.filter((post) => post.how);
  setTabIcon(unread.length);
  wrap.append(header(unread.length));
  if (data.note) wrap.append(troubleNote());

  const gray = drawnGray = isGray();
  const shown = gray ? posts : unread;
  if (!shown.length) wrap.append(data.no_subs ? noSubs() : nothingNew());
  // The server marks the leads; gray, a read one that held a top place stays there.
  const leads = shown.filter((post) => (post.how ? data.top_ids.includes(post.id) : post.lead));
  if (leads.length) wrap.append(leadSection(leads));
  if (unread.length || gray) wrap.append(...topicSections(shown, leads));
  const popular = shown.filter((post) => post.popular && !leads.includes(post));
  if (popular.length) wrap.append(popularSection(popular));
  if (read.length && !gray) wrap.append(shelf(read));
}

/** No first list yet, because Reddit refuses: ask for a session. */
function askForSession(wrap) {
  wrap.append(head(),
    el("section", { class: "welcome" }, el("h2", {}, data.session.missing ? "Reddit asks for a login" : "Reddit does not let us in yet"),
      el("p", { class: "notice" }, data.error),
      ...sessionPart(async () => redraw(await getJson("/list.json") || {}))));
  askAgain(wrap, ASK_ERROR_MS); // Reddit may let us in again by itself
}

/** Look every `pause` ms whether something changed, and draw that. A session being typed is left alone. */
function askAgain(wrap, pause) {
  setTimeout(async () => {
    const fresh = await getJson("/list.json");
    if (!wrap.isConnected) return;
    const state = (list) => JSON.stringify([list.loading, list.error, list.session]);
    if (fresh && state(fresh) !== state(data) && !wrap.querySelector("input")?.value) redraw(fresh);
    else askAgain(wrap, pause);
  }, pause);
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
    wantsSession() ? el("a", { href: "/settings#reddit-and-backup" }, data.session.missing ? "Add a Reddit login" : "Check the Reddit login") : "");
}

function masthead() {
  // Some browsers hide the time zone, so the server's date wins when its owner set TZ. Noon, so no zone moves that date.
  const date = (data.today ? new Date(data.today + "T12:00:00") : new Date()).toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
  return el("div", { class: "masthead" }, el("div", { class: "kicker" }, date), el("h1", {}, el("a", { href: "/", title: "Load the list again" }, mastMark(), data.name)));
}

function head(count = "") {
  return el("header", { class: "home-head" }, masthead(),
    el("div", { class: "head-right" }, count, el("a", { class: "tool", href: "/settings", title: "Theme, subs, how the list fills" }, "Settings")));
}

function header(unreadCount) {
  const hint = !unreadCount && data.frees ? `The next place frees up in ${until(data.frees)}.` : "";
  return head(el("span", { class: "left-pill", title: hint }, `${unreadCount} to read`));
}

function nothingNew() {
  // A countdown, never a clock time: some browsers report UTC to pages.
  const next = data.frees ? `The next place frees up in ${until(data.frees)}.` : "Places fill as posts that stand out come in.";
  return el("section", { class: "finished" }, el("div", { class: "fin-rule" }),
    el("h2", {}, "Nothing worth reading right now."),
    el("p", { class: "fin-next" }, next),
    el("p", { class: "muted" }, "A free place takes only a post that clears the bar on Settings."));
}

function noSubs() {
  return el("section", { class: "finished" }, el("div", { class: "fin-rule" }), el("h2", {}, "None of your subs is on."),
    el("p", { class: "muted" }, "Turn one on, or add one, in ", el("a", { class: "th-back", href: "/settings" }, "Settings"), "."));
}

function leadSection(leads) {
  const rows = leads.flatMap((post, i) => (i ? [el("div", { class: "lead-rule" }), postRow(post, true)] : [postRow(post, true)]));
  return el("section", { class: "topic lead", style: `--c:${leads[0].t.color}` },
    el("h2", { class: "sec-label" }, leads.length > 1 ? "Top stories" : "Top story"), ...rows);
}

/** A section per topic. Posts arrive in display order, read ones included. */
function topicSections(shown, leads) {
  return data.order.map((key) => topics.find((topic) => topic.key === key)).filter(Boolean).flatMap((topic) => {
    const mine = shown.filter((post) => !leads.includes(post) && !post.popular && post.topic === topic.key);
    if (!mine.length) return [];
    return [el("section", { class: "topic", "data-counts": "", style: `--c:${topic.color}` },
      el("h2", { class: "sec-label" }, topic.name, el("span", { class: "muted" }, ` · ${mine.filter((post) => !post.how).length}`)),
      ...mine.map((post) => postRow(post)))];
  });
}

function popularSection(popular) {
  return el("section", { class: "topic popular", style: "--c:var(--muted)" },
    el("h2", { class: "sec-label" }, "Popular on Reddit", el("span", { class: "muted" }, ` · ${popular.length}`)),
    ...popular.map((post) => postRow(post)));
}

function shelf(read) {
  return el("details", { class: "shelf" },
    el("summary", {}, `Already read · ${read.length}`),
    ...read.map((post) => el("a", { class: "shelf-row", href: "/posts/" + post.id }, chip(post, post.t), el("span", {}, post.title),
      el("span", { class: "muted" }, post.how === "skip" ? "skipped" : "read"))));
}
