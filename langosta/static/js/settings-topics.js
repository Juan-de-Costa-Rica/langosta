// Settings, topics and subs: add, rename and move, with each sub's record and switch.

import { data, el, topics } from "./dom.js";
import { stepper } from "./settings-controls.js";
import { post } from "./requests.js";
import { celebrate, savedReload } from "./settings-toast.js";

/** The add-a-sub form, a card per topic and the new-topic form. `rows` are the topics as the server takes them; `save` stores a new version. */
export function topicsPart(rows, save) {
  return [addSubForm(), ...topics.map((topic) => topicCard(topic, rows, save)), addTopicForm(rows, save)];
}

function addSubForm() {
  const name = el("input", { type: "text", placeholder: "Add a sub, like selfhosted", "aria-label": "Sub to add", autocomplete: "off", spellcheck: "false" });
  const topic = el("select", { "aria-label": "Topic for the sub" }, ...topics.map((t) => el("option", { value: t.key }, t.name)));
  const say = el("span", { class: "muted form-note", role: "status" });
  const add = async (e) => {
    e.preventDefault();
    say.textContent = "Checking…";
    const answer = await post("/subs", { sub: name.value, topic: topic.value });
    if (answer.error) { say.textContent = answer.error; return; }
    say.textContent = `r/${answer.sub} added. Its posts join your list in a minute or two.`;
    setTimeout(() => savedReload(`r/${answer.sub} added`), 1200);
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

function topicCard(topic, rows, save) {
  const subs = data.subs.filter((sub) => sub.topic === topic.key);
  const entry = rows.find((t) => t.key === topic.key);
  const move = (name, to) => {
    entry.subs = entry.subs.filter((other) => other !== name);
    rows.find((t) => t.key === to).subs.push(name);
    save(rows);
  };
  const remove = () => {
    save(rows.filter((other) => other !== entry));
  };
  return el("section", { class: "topic set-topic", style: `--c:${topic.color}` },
    el("div", { class: "topic-head" }, el("i", { class: "topic-dot" }), renameButton(topic, (name) => save(rows.map((row) => (row === entry ? { ...row, name } : row)))),
      el("span", { class: "muted" }, `${subs.filter((sub) => !sub.off).length} of ${subs.length} on`),
      placesControl(topic, subs, (slots) => save(rows.map((row) => (row === entry ? { ...row, slots } : row)))),
      subs.length ? "" : el("button", { class: "tool", title: "Remove this empty topic", onclick: remove }, "Remove")),
    el("div", { class: "set-subs" }, ...subs.map((sub) => subLine(sub, subMenu(sub, topic.key, move)))));
}

/** A topic with no sub on holds no places, so it says why in place of the stepper. */
function placesControl(topic, subs, setPlaces) {
  const why = (text) => el("span", { class: "topic-places muted" }, text);
  if (!subs.length) return why("No subs yet: add one, move one here, or remove the topic");
  if (subs.every((sub) => sub.off)) return why("Every sub is Off, so it holds no places");
  return el("span", { class: "topic-places" }, el("span", { class: "muted" }, "places"),
    stepper(data.places.slots[topic.key], 0, 15, setPlaces));
}

function renameButton(topic, rename) {
  const button = el("button", { class: "topic-name", title: "Rename", onclick: () => {
    const input = el("input", { type: "text", value: topic.name, maxlength: "30", class: "topic-rename" });
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter") input.blur();
      if (e.key === "Escape") { input.value = topic.name; input.blur(); }
    });
    input.addEventListener("blur", () => {
      const name = input.value.trim();
      if (name && name !== topic.name) rename(name);
      else input.replaceWith(button);
    });
    button.replaceWith(input);
    input.focus();
    input.select();
  } }, topic.name);
  return button;
}

/** Move a sub to another topic, or remove it. */
function subMenu(sub, topicKey, move) {
  const REMOVE = "remove";
  const menu = el("select", { class: "sub-move", title: "Move or remove", "aria-label": `Move or remove r/${sub.sub}`, onchange: async () => {
    if (menu.value !== REMOVE) return move(sub.sub, menu.value);
    if (!confirm(`Remove r/${sub.sub} from your subs? Its posts leave your list. You can add it again any time.`)) {
      menu.value = topicKey;
      return;
    }
    const response = await fetch(`/subs/${sub.sub}/remove`, { method: "POST" });
    if (response.ok) { savedReload(`r/${sub.sub} removed`); return; }
    alert(await response.text());
    menu.value = topicKey;
  } },
  el("option", { value: topicKey, selected: "selected" }, "Move…"),
  ...topics.filter((other) => other.key !== topicKey).map((other) => el("option", { value: other.key }, other.name)),
  el("option", { value: REMOVE }, "✕ Remove r/" + sub.sub));
  return menu;
}

/** A sub, what was done with its posts lately, its menu and its On/Off switch. */
function subLine(sub, menu) {
  const usual = Math.round(sub.usual || 0);
  const facts = [sub.opens || sub.skips ? "" : "no reads yet", sub.opens ? `${sub.opens} read` : "", sub.skips ? `${sub.skips} skipped` : "",
    usual ? `~${usual} comment${usual === 1 ? "" : "s"} a post` : ""].filter(Boolean).join(" · ");
  const button = el("button", { class: "sub-switch", role: "switch", "aria-label": "r/" + sub.sub });
  const line = el("div", { class: "sub-line" }, el("span", { class: "sub-name" }, "r/" + sub.sub), el("span", { class: "muted sub-facts" }, facts), menu, button);
  const draw = () => {
    button.textContent = sub.off ? "Off" : "On";
    button.setAttribute("aria-checked", String(!sub.off));
    line.classList.toggle("off", sub.off);
    button.classList.toggle("is-off", sub.off);
  };
  button.addEventListener("click", async () => {
    const response = await fetch(`/subs/${sub.sub}/${sub.off ? "on" : "off"}`, { method: "POST" });
    if (!response.ok) return;
    sub.off = !sub.off;
    draw();
    celebrate(`r/${sub.sub} ${sub.off ? "off" : "on"}`);
  });
  draw();
  return line;
}
