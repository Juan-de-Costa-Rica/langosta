// The controls of Settings: segmented switches, steppers, word chips, theme tiles and the dot meter.

import { el, tabCount, topics } from "./dom.js";
import { sign } from "./icons.js";
import { post } from "./requests.js";
import { change } from "./settings-save.js";
import { celebrate } from "./settings-toast.js";
import { local } from "./storage.js";

/** Show `picked` as the choice among `buttons` before the server has it, and take that back if `save` answers false. */
async function pick(buttons, picked, save) {
  const before = buttons.map((button) => button.getAttribute("aria-checked") === "true");
  const show = (isOn) => buttons.forEach((button, i) => {
    button.classList.toggle("on", isOn(button, i));
    button.setAttribute("aria-checked", String(isOn(button, i)));
  });
  show((button) => button === picked);
  if (await save() === false) show((_, i) => before[i]);
}

/** A row of choices: [[value, label, hint]]. `on(value)` saves the picked one. */
export function segmented(choices, now, on) {
  const buttons = choices.map(([value, label, hint]) =>
    el("button", { class: "tool" + (now === value ? " on" : ""), role: "radio", "aria-checked": String(now === value), title: hint || null,
      onclick: ({ currentTarget }) => { if (value !== now) pick(buttons, currentTarget, () => on(value)); } }, label));
  return el("div", { class: "seg", role: "radiogroup" }, ...buttons);
}

export function toggle(isOn, on, label) {
  const button = el("button", { class: "sub-switch" + (isOn ? "" : " is-off"), role: "switch", "aria-checked": String(isOn), "aria-label": label,
    onclick: async () => {
      button.classList.toggle("is-off", isOn);
      if (await on(!isOn) === false) button.classList.toggle("is-off", !isOn);
    } });
  return button;
}

export function tabCountSwitch() {
  const button = toggle(tabCount.isOn(), (on) => {
    tabCount.set(on);
    const fresh = tabCountSwitch();
    button.replaceWith(fresh);
    fresh.focus();
    if (tabCount.isOn() === on) celebrate();
  }, "Unread in the tab");
  return button;
}

/** The hidden words as chips that a click removes, and a box for one more. */
export function hiddenWords(words, on) {
  const input = el("input", { type: "text", placeholder: "Add a word or a name", maxlength: "60", "aria-label": "Word to hide" });
  const add = (event) => {
    event.preventDefault();
    if (input.value.trim()) on([...words, input.value.trim()]);
  };
  const remove = (word) => el("button", { class: "tool word", title: `Show posts with "${word}" again`, onclick: () => on(words.filter((other) => other !== word)) }, word, sign("close"));
  return el("div", { class: "words" }, ...words.map(remove),
    el("form", { class: "set-form", onsubmit: add }, input, el("button", { class: "tool", type: "submit" }, "Hide")));
}

/** Save the settings as a file, or replace them with one. */
export function backupControl() {
  const file = el("input", { type: "file", accept: "application/json,.json", hidden: "", onchange: async () => {
    let backup = null;
    try { backup = JSON.parse(await file.files[0].text()); } catch { /* the server says what is wrong */ }
    if (backup && !confirm("Replace your topics, subs and settings with this backup?")) return;
    const answer = await change(() => post("/hn/settings/restore", backup || {}), "Backup restored");
    if (answer.error) alert(answer.error);
  } });
  return el("div", { class: "backup" }, el("a", { class: "tool", href: "/hn/settings/backup.json", download: "langosta-settings.json" }, "Save a backup"),
    el("button", { class: "tool", onclick: () => file.click() }, "Restore one…"), file);
}

export function stepper(value, min, max, on) {
  const number = el("span", { class: "step-n" }, String(value));
  const step = (by) => {
    const next = Math.min(max, Math.max(min, value + by));
    if (next === value) return;
    value = next;
    number.textContent = String(next);
    on(next);
  };
  return el("span", { class: "stepper" }, el("button", { class: "tool", "aria-label": "Less", onclick: () => step(-1) }, "−"), number,
    el("button", { class: "tool", "aria-label": "More", onclick: () => step(1) }, "+"));
}

/** Tiles that each draw a tiny page: [{key, title, help, sketch}]. `save(key)` keeps the picked one. */
export function tiles(choices, now, save) {
  const all = choices.map(({ key, title, help, sketch }) =>
    el("button", { class: "tp-tile" + (now === key ? " on" : ""), role: "radio", "aria-checked": String(now === key), onclick: ({ currentTarget }) => pick(all, currentTarget, () => save(key)) },
      sketch, el("b", {}, title), el("span", {}, help), el("i", { class: "tp-check" }, sign("check"))));
  return all;
}

export const tileBox = (className, label) => el("div", { class: className, role: "radiogroup", "aria-label": label });

const lines = () => [0, 1, 2, 3].map(() => el("i", { class: "tp-line" }));

export function themePicker() {
  const choices = [["", "Auto", "Follows your system, day and night."], ["light", "Light", "White paper."], ["dark", "Dark", "Easy on the eyes at night."]];
  const box = tileBox("top-picker theme-picker", "Theme");
  const sketch = (key) => el("div", { class: "tp-page th-sketch th-" + (key || "auto"), "aria-hidden": "true" },
    el("i", { class: "tp-bar tp-big" }), el("i", { class: "tp-rule" }), ...lines());
  const choose = (key) => {
    if (key) {
      local.setItem("theme", key);
      document.documentElement.dataset.theme = key;
    } else {
      local.removeItem("theme");
      delete document.documentElement.dataset.theme;
    }
    draw();
    celebrate();
  };
  const draw = () => box.replaceChildren(...tiles(
    choices.map(([key, title, help]) => ({ key, title, help, sketch: sketch(key) })), local.getItem("theme") || "", choose));
  draw();
  return box;
}

/** A dot per place in the list, in its topic's color; top stories and Popular as rings. */
export function paperMeter(places) {
  const dots = [];
  const keys = [];
  const add = (count, color, name, ring) => {
    const shape = ring ? "ring" : "";
    for (let i = 0; i < count; i++) dots.push(el("i", { class: shape, style: `--c:${color};--k:${dots.length}`, title: name }));
    if (count) keys.push(el("span", { class: "meter-key", style: `--c:${color}` }, el("i", { class: shape }), `${name} `, el("b", {}, String(count))));
  };
  for (const topic of topics) add(places.slots[topic.key] || 0, topic.color, topic.name, false);
  add(places.tops, "var(--accent)", "Top stories", true);
  add(places.popular, "var(--muted)", "Popular", true);
  return el("div", { class: "meter" }, el("div", { class: "meter-dots" }, ...dots), el("div", { class: "meter-keys" }, ...keys));
}
