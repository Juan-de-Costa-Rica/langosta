// Settings, topics and subs: find, add, rename and move, with each sub's record and switch. Topics are folded until opened.

import { data, el, reveal, topics } from "./dom.js";
import { stepper } from "./settings-controls.js";
import { post } from "./requests.js";
import { change, renewCounts, saveAfterClick } from "./settings-save.js";
import { topicGrip } from "./settings-order.js";
import { celebrate } from "./settings-toast.js";
import { session } from "./storage.js";

const MOST_PLACES = 15;

// The open topics stay open when the page is drawn anew, and over a visit elsewhere.
const opened = new Set((session.getItem("open-topics") || "").split(" ").filter(Boolean));

function keepOpen(key, open) {
  if (open) opened.add(key);
  else opened.delete(key);
  session.setItem("open-topics", [...opened].join(" "));
}

/**
 * The search box, the add-a-sub form, a card per topic and the new-topic form. `rows` are the topics as the server takes them.
 * `save.topics` stores a new version of them, `save.drop` removes one with its subs, `save.places` stores the new number of one
 * and `save.order` their order in `rows`; `redrawCounts` shows new counts.
 */
export function topicsPart(rows, save, redrawCounts) {
  const order = orderLine(save.mostReadFirst);
  const cards = topics.map((topic) => topicCard(topic, rows, save, redrawCounts, order.draw));
  return [addSubForm(), el("div", { class: "topic-tools" }, order.element, findBox(cards)), ...cards.map((card) => card.element), addTopicForm(rows, save.topics)];
}

/** Says who orders the topics, with the way back from the reader's own order. */
function orderLine(mostReadFirst) {
  const element = el("p", { class: "set-help topic-order" });
  const draw = () => element.replaceChildren(...(data.places.own_order
    ? ["Your own order. ", el("button", { onclick: mostReadFirst }, "Put what I read most first")]
    : ["The topics you read most come first. Drag one to set your own order."]));
  if (topics.length > 1) draw();
  return { element, draw };
}

/** Shows only the subs whose name holds what is typed, in their topics. */
function findBox(cards) {
  const none = el("p", { class: "muted", role: "status" });
  const find = () => {
    const word = input.value.trim().toLowerCase().replace(/^\/?r\//, "");
    input.closest("section").classList.toggle("searching", Boolean(word));
    const found = cards.map((card) => card.find(word)).reduce((sum, count) => sum + count, 0);
    none.textContent = word && !found ? "None of your subs has that in its name." : "";
  };
  const input = el("input", { type: "search", placeholder: `Find one of your ${data.subs.length} subs`, "aria-label": "Find one of your subs", autocomplete: "off", spellcheck: "false", oninput: find });
  return el("div", { class: "set-form find-sub" }, input, none);
}

function addSubForm() {
  const name = el("input", { type: "text", placeholder: "Add a sub, like selfhosted", "aria-label": "Sub to add", autocomplete: "off", spellcheck: "false" });
  const topic = el("select", { "aria-label": "Topic for the sub" }, ...topics.map((t) => el("option", { value: t.key }, t.name)));
  const say = el("span", { class: "muted form-note", role: "status" });
  const add = async (e) => {
    e.preventDefault();
    say.textContent = "Checking…";
    const request = async () => {
      const added = await post("/hn/subs", { sub: name.value, topic: topic.value });
      if (!added.error) keepOpen(topic.value, true);
      return added;
    };
    const answer = await change(request, ({ sub }) => `r/${sub} added. Its posts come to your list in a minute or two.`);
    if (answer.error) say.textContent = answer.error;
  };
  return el("form", { class: "set-form add-sub", onsubmit: add }, name, topic, el("button", { class: "tool", type: "submit" }, "Add"), say);
}

function addTopicForm(rows, save) {
  const name = el("input", { type: "text", placeholder: "New topic name", "aria-label": "New topic name", maxlength: "30" });
  const add = (e) => {
    e.preventDefault();
    if (!name.value.trim()) return;
    save([...rows, { key: "", name: name.value.trim(), slots: null, subs: [] }]);
  };
  return el("form", { class: "set-form add-topic", onsubmit: add }, name, el("button", { class: "tool", type: "submit" }, "Add topic"),
    el("span", { class: "muted" }, "Then move subs into it."));
}

function topicCard(topic, rows, save, redrawCounts, drawOrder) {
  const subs = data.subs.filter((sub) => sub.topic === topic.key);
  const entry = rows.find((t) => t.key === topic.key);
  const edit = (part) => save.topics(rows.map((row) => (row === entry ? { ...row, ...part } : row)));
  let places = entry.slots ?? data.places.slots[topic.key];
  const setPlaces = (slots) => {
    entry.slots = places = slots;
    drawCrowd();
    save.places(topic.key, slots);
  };
  const move = (name, to) => {
    keepOpen(to, true);
    return save.topics(rows.map((row) => {
      if (row === entry) return { ...row, subs: row.subs.filter((other) => other !== name) };
      return row.key === to ? { ...row, subs: [...row.subs, name] } : row;
    }));
  };
  const remove = () => {
    if (!subs.length) return save.topics(rows.filter((other) => other !== entry));
    const count = `${subs.length} ${subs.length === 1 ? "sub" : "subs"}`;
    if (confirm(`Remove ${topic.name} and its ${count}? Their posts leave your list.`)) save.drop(topic.key, subs.map((sub) => sub.sub));
  };
  const moveTo = (place) => {
    rows.splice(rows.indexOf(entry), 1);
    rows.splice(place, 0, entry);
    save.order(`${topic.name} is number ${place + 1}`);
    drawOrder();
  };
  const switched = async () => {
    drawState();
    await renewCounts();
    redrawCounts();
    places = entry.slots ?? data.places.slots[topic.key];
    drawState();
  };
  const lines = subs.map((sub) => ({ name: sub.sub.toLowerCase(), element: subLine(sub, subMenu(sub, topic.key, move), switched) }));
  const body = el("div", { class: "set-subs", id: `subs-${topic.key}` }, ...lines.map((line) => line.element));
  const fold = el("button", { class: "topic-name", "aria-controls": body.id }, topic.name);
  const rename = renameButton(topic, fold, (name) => edit({ name }));
  const show = (open) => {
    fold.setAttribute("aria-expanded", String(open));
    body.hidden = rename.hidden = !open;
    if (subs.length) removing.hidden = !open;
  };
  const toggle = (event) => {
    if (event.target !== fold && event.target.closest("button, input, .topic-places")) return;
    if (!searching) keepOpen(topic.key, body.hidden);
    show(body.hidden);
    if (!body.hidden) reveal(body);
  };
  let searching = false;
  const find = (word) => {
    searching = Boolean(word);
    const found = lines.filter((line) => line.name.includes(word));
    for (const line of lines) line.element.hidden = !found.includes(line);
    element.hidden = searching && !found.length;
    show(searching || opened.has(topic.key));
    return found.length;
  };
  // A topic with subs offers to go only while it is open, an empty one always.
  const removing = topics.length === 1 ? el("span", { class: "muted last-topic" }, "The last topic stays")
    : el("button", { class: "tool", title: subs.length ? "Remove this topic and its subs" : "Remove this empty topic", onclick: remove },
      subs.length ? "Remove topic" : "Remove");
  const crowd = el("span", { class: "topic-crowd muted" });
  const drawCrowd = () => {
    const on = subs.filter((sub) => !sub.off).length;
    const most = Math.min(on, MOST_PLACES);
    crowd.hidden = !places || on <= places;
    crowd.replaceChildren(`${on} subs share ${places} ${places === 1 ? "place" : "places"}`, most > places ? el("button", { onclick: () => {
      setPlaces(most);
      drawState();
    } }, `Raise to ${most}`) : "");
  };
  const state = el("span", { class: "topic-state" });
  const drawState = () => {
    drawCrowd();
    state.replaceChildren(el("span", { class: "muted" }, `${subs.filter((sub) => !sub.off).length} of ${subs.length} on`),
      rename, subs.length ? removing : "", crowd, placesControl(subs, places, setPlaces));
  };
  drawState();
  const element = el("section", { class: "topic set-topic", style: `--c:${topic.color}` },
    el("div", { class: "topic-head", onclick: toggle }, topics.length > 1 ? topicGrip(topic.name, moveTo) : "", fold, state,
      subs.length ? "" : removing),
    body);
  show(opened.has(topic.key));
  return { element, find };
}

/** A topic with no sub on holds no places, so it says why in place of the stepper. */
function placesControl(subs, places, setPlaces) {
  const why = (text) => el("span", { class: "topic-places muted" }, text);
  if (!subs.length) return why(topics.length > 1 ? "No subs yet: add one, move one here, or remove the topic" : "No subs yet: add one");
  if (subs.every((sub) => sub.off)) return why("Every sub is Off, so it holds no places");
  return el("span", { class: "topic-places" }, el("span", { class: "muted" }, "places"),
    stepper(places, 0, MOST_PLACES, setPlaces));
}

/** Turns the topic's name, `label`, into a field. */
function renameButton(topic, label, rename) {
  const button = el("button", { class: "tool", "aria-label": `Rename ${topic.name}`, onclick: () => {
    const input = el("input", { type: "text", value: topic.name, maxlength: "30", class: "topic-rename", "aria-label": "Topic name" });
    input.addEventListener("keydown", (e) => {
      if (e.key !== "Enter" && e.key !== "Escape") return;
      e.preventDefault(); // or the same Enter presses the button
      if (e.key === "Escape") input.value = topic.name;
      button.focus();
    });
    input.addEventListener("blur", () => {
      const name = input.value.trim();
      if (name && name !== topic.name) saveAfterClick(() => rename(name));
      else input.replaceWith(label);
    });
    label.replaceWith(input);
    input.focus();
    input.select();
  } }, "Rename");
  return button;
}

/** Turn a sub "on" or "off", or "remove" it. Returns what went wrong, or "". */
async function changeSub(name, action) {
  try {
    const response = await fetch(`/hn/subs/${name}/${action}`, { method: "POST" });
    return response.ok ? "" : await response.text();
  } catch {
    return "The server did not answer. Try again.";
  }
}

/** Move a sub to another topic, or remove it. */
function subMenu(sub, topicKey, move) {
  const REMOVE = "remove";
  let byKey = false;  // on Windows and Linux an arrow key changes a closed menu, so a move by key asks first
  const menu = el("select", { class: "sub-move", title: "Move or remove", "aria-label": `Move or remove r/${sub.sub}`, onkeydown: () => { byKey = true; }, onpointerdown: () => { byKey = false; }, onchange: async () => {
    if (menu.value !== REMOVE) {
      if (!byKey || confirm(`Move r/${sub.sub} to ${menu.selectedOptions[0].textContent}?`)) await move(sub.sub, menu.value);
    } else if (confirm(`Remove r/${sub.sub} from your subs? Its posts leave your list. You can add it again any time.`)) {
      const { error } = await change(async () => ({ error: await changeSub(sub.sub, "remove") }), `r/${sub.sub} removed`);
      if (error) alert(error);
    }
    menu.value = topicKey;
  } },
  el("option", { value: topicKey, selected: "selected" }, "Move…"),
  ...topics.filter((other) => other.key !== topicKey).map((other) => el("option", { value: other.key }, other.name)),
  el("option", { value: REMOVE }, "Remove r/" + sub.sub));
  return menu;
}

/** A sub, what was done with its posts lately, its menu and its On/Off switch. `changed` is called after a switch. */
function subLine(sub, menu, changed) {
  const usual = Math.round(sub.usual || 0);
  const facts = [sub.opens || sub.skips ? "" : "no reads yet", sub.opens ? `${sub.opens} read` : "", sub.skips ? `${sub.skips} skipped` : "",
    usual ? `~${usual} comment${usual === 1 ? "" : "s"}` : ""].filter(Boolean).join(" · ");
  const button = el("button", { class: "sub-switch", role: "switch", "aria-label": "r/" + sub.sub });
  const line = el("div", { class: "sub-line" }, el("span", { class: "sub-name" }, "r/" + sub.sub), el("span", { class: "muted sub-facts" }, facts, usual ? el("span", { class: "a-post" }, " a post") : ""), menu, button);
  const draw = () => {
    button.textContent = sub.off ? "Off" : "On";
    button.setAttribute("aria-checked", String(!sub.off));
    line.classList.toggle("off", sub.off);
    button.classList.toggle("is-off", sub.off);
  };
  button.addEventListener("click", async () => {
    const error = await changeSub(sub.sub, sub.off ? "on" : "off");
    if (error) { alert(error); return; }
    sub.off = !sub.off;
    draw();
    changed();
    celebrate(`r/${sub.sub} ${sub.off ? "off" : "on"}`);
  });
  draw();
  return line;
}
