// The Settings page. Each change saves at once.

import { data, el, mastMark, renew, topics } from "./dom.js";
import { sessionPart } from "./session.js";
import { backupControl, hiddenWords, paperMeter, readSwitch, segmented, stepper, themePicker, toggle } from "./settings-controls.js";
import { drawWith, refresh, save, saveNumber } from "./settings-save.js";
import { celebrate } from "./settings-toast.js";
import { topicsPart } from "./settings-topics.js";

export function settingsPage() {
  drawWith(redraw);
  document.body.append(page());
  document.getElementById(location.hash.slice(1))?.scrollIntoView();
}

function page(redrawn = false) {
  const { places } = data;
  const saving = (key) => (value) => save({ [key]: value });
  const counts = [placesCount(redrawn), pickySetting(saving)];
  const redrawCounts = () => {
    const fresh = [placesCount(true), pickySetting(saving)];
    fresh.forEach((element, i) => counts[i].replaceWith(element));
    counts.splice(0, counts.length, ...fresh);
  };
  const saveCount = (part) => saveNumber(part, () => { redrawCounts(); celebrate(); });
  // A topic without a number of its own keeps learning how many places it deserves.
  const rows = topics.map((topic) => ({ key: topic.key, name: topic.name, slots: places.chosen[topic.key], subs: [...topic.subs] }));
  const sections = [
    listSection(places, saving, counts[0]), cutSection(places, saving, saveCount, counts[1]), combineSection(places, saving), lookSection(), systemSection(),
    topicsSection(rows, (topicRows) => save({ topics: topicRows }), () => saveCount({ topics: rows }), redrawCounts),
  ];
  return el("main", { class: "home-wrap set-page" }, header(), jumpRow(sections), ...sections);
}

/** The page anew in its place: the scroll, the search and the focus stay. */
function redraw(fresh, word, focused) {
  const old = document.querySelector("main");
  const top = scrollY;
  const search = old.querySelector(".find-sub input").value;
  const name = nameOf(focused);
  renew(fresh);
  const main = page(true);
  old.replaceWith(main);
  if (search) {
    const box = main.querySelector(".find-sub input");
    box.value = search;
    box.dispatchEvent(new Event("input"));
  }
  scrollTo({ top, behavior: "instant" });
  [...main.querySelectorAll("button, select, input")].find((element) => name && nameOf(element) === name)?.focus({ preventScroll: true });
  if (word) celebrate(word);
}

/** What tells a control apart: its section and its label. "" for none. */
function nameOf(control) {
  const label = control?.matches?.("button, select, input") && (control.getAttribute("aria-label") || control.placeholder || control.textContent);
  return label ? `${control.closest("section[id]")?.id} ${label}` : "";
}

function header() {
  return el("header", { class: "home-head set-head" },
    el("div", {}, el("div", { class: "kicker" }, data.name),
      el("h1", {}, mastMark(), "Settings"),
      el("p", { class: "set-sub" }, "Every change saves at once.")),
    el("div", { class: "head-right" }, el("a", { class: "th-back", href: "/" }, "‹ All posts")));
}

function jumpRow(sections) {
  const link = (section) => el("a", { href: "#" + section.id, style: `--h:${section.dataset.hue}`, onclick: (event) => {
    event.preventDefault();
    section.scrollIntoView({ behavior: "smooth", block: "start" });
  } }, section.dataset.title);
  return el("nav", { class: "set-jump", "aria-label": "Settings sections" }, ...sections.map(link));
}

const slug = (title) => title.toLowerCase().replace(/[^a-z0-9]+/g, "-");

function section(title, hue, subtitle, className, ...parts) {
  return el("section", { class: className, id: slug(title), "data-title": title, "data-hue": hue, style: `--h:${hue}` },
    el("h2", { class: "set-title" }, title), el("p", { class: "set-sub" }, subtitle), ...parts);
}

const card = (title, hue, subtitle, ...parts) => section(title, hue, subtitle, "set-card", ...parts);

/** A setting: its name, then the control over a line of help. */
function setting(label, control, help, tag) {
  return el("div", { class: "set-row" },
    el("div", { class: "set-label" }, el("span", {}, label), tag ? el("span", { class: "set-tag" }, tag) : ""),
    el("div", { class: "set-ctl" }, control, help ? el("p", { class: "set-help" }, help) : ""));
}

function topicsSection(...parts) {
  return section("Topics and subs", "#d9412b",
    "Click a topic to see its subs. Places set how many of its posts the list holds. Off pauses a sub.", "set-topics", ...topicsPart(...parts));
}

/** The number of places, and a dot for each. A `redrawn` one does not play its entrance again. */
function placesCount(redrawn) {
  const { places } = data;
  return el("div", { class: "set-hero" + (redrawn ? " still" : "") },
    el("div", { class: "hero-n" }, el("b", {}, String(places.cap)), el("span", {}, "places")),
    paperMeter(places),
    places.fixed ? "" : el("p", { class: "set-help" }, "Topics follow what you read, until you set their places yourself."));
}

function listSection(places, saving, count) {
  return card("Your list", "#b45309", "The best of the last day that you have not seen.",
    count,
    setting("Top stories", segmented([["both", "Big news + For you"], ["big", "Big news"], ["off", "None"]], places.top, saving("top")),
      "Big news is what several subs are talking about. For you is the one post that stands out most in your subs."),
    setting("After you read", segmented([[false, "Keep the place"], [true, "Fill it at once"]], places.refill, saving("refill")),
      "Keep: a read post holds its place until it is a day old, so the list has an end. Fill: a new post takes the place right away."),
    places.refill ? "" : setting("Read posts", readSwitch(), "Gray where they were, or under Already read at the bottom.", "this device"));
}

function pickySetting(saving) {
  const { bar } = data.places;
  const size = data.sizes[bar];
  const effect = size ? ` Your list holds ${size} posts now.` : "";
  return setting("How picky", segmented([["loose", "Loose"], ["normal", "Normal"], ["strict", "Strict"]].map(withSize), bar, saving("bar")),
    `How much a post must stand out in its sub. A place stays empty when nothing does.${effect}`);
}

function cutSection(places, saving, saveCount, picky) {
  return card("What makes the cut", "#7c3aed", "Which posts may take a place.",
    picky,
    setting("Per sub", stepper(places.per_sub, 1, 5, (per_sub) => saveCount({ per_sub })), "At most this many posts of one sub in a topic."),
    setting("From Popular", stepper(places.popular, 0, 10, (popular) => saveCount({ popular })), "Posts from Reddit's Popular page, outside your subs."),
    setting("Hidden words", hiddenWords(places.hidden_words, saving("hidden_words")), "Posts with one of these words in the title stay off the list."),
    setting("Adult posts", toggle(places.adult, saving("adult"), "Adult posts"), "Show posts marked as adult content on the list. A link to one always opens."));
}

function withSize([key, label]) {
  const size = data.sizes[key];
  return [key, label, size ? `about ${size} posts today` : ""];
}

function combineSection(places, saving) {
  return card("Combine similar posts", "#0f766e", "Other posts about the same news join the post you open.",
    setting("Combine from", segmented([["post", "Off"], ["mine", "My subs"], ["all", "All of Reddit"]], places.mix, saving("mix")),
      "Their comments join in, with a button per post for its article. All of Reddit also counts them toward big news, and asks Reddit more often."));
}

function lookSection() {
  return card("Look", "#2563eb", "On this device. Auto follows your system.", themePicker());
}

function systemSection() {
  return card("Reddit and backup", "#475569", "What this Langosta reads with, and a copy of your settings.",
    el("div", { class: "set-row" }, el("div", { class: "set-label" }, "Reddit session"),
      el("div", { class: "set-ctl" }, ...sessionPart(() => refresh("Reddit session saved")))),
    setting("Backup", backupControl(), "Your topics, subs and settings in one file. The Reddit session is not in it."));
}
