// An answer's line has the color of the sub's topic, or of its sub while a story is told in several; a hidden score is a dot in that color, and what is folded has a red count.
import { report, until, wait } from "./common.js";

const seen = (color) => { const probe = document.body.appendChild(document.createElement("i")); probe.style.color = color; const shown = getComputedStyle(probe).color; probe.remove(); return shown; };
const mixed = (color) => seen(`color-mix(in srgb, color-mix(in srgb, #fff var(--lift), ${color}) var(--tone), var(--bg))`);
const line = (answer) => getComputedStyle(answer.querySelector(":scope > .gut .rail"), "::before").backgroundColor;

async function check() {
  if (!await until(() => document.querySelector(".cm.d0"))) return "no answers";
  const { post, topics } = JSON.parse(document.getElementById("data").textContent);
  const only = [...document.querySelectorAll(".mix-subs:not([hidden]) .mix-only")].at(-1);
  if (document.querySelector(".mix-subs")) await until(() => document.querySelector(".cm.has-sub"));
  let color = topics.find((topic) => topic.subs.includes(post.sub))?.color || "var(--muted)";
  if (only) {
    only.click();
    await wait(400);
    color = getComputedStyle(only.closest(".mix-chip")).getPropertyValue("--c");
  }
  const answers = [...document.querySelectorAll(".cm.d0:not(.bot)")];
  const [first] = answers;
  const reply = document.querySelector(".cm.d1");
  if (line(first) !== mixed(color)) return `line ${line(first)}, not ${mixed(color)}`;
  if (reply && line(reply) === line(first)) return "a reply has the color too";
  if (post.id === "text2" && !document.querySelector(".unscored")) return "no hidden score";
  const dot = answers.map((answer) => answer.querySelector(":scope > .gut .unscored")).find(Boolean);
  if (dot && getComputedStyle(dot).color !== seen(`color-mix(in srgb, #fff var(--lift), ${color})`)) return `dot ${getComputedStyle(dot).color}`;
  const parent = answers.find((answer) => answer.querySelector(".cm-kids"));
  parent.querySelector(".cm-head").click();
  const count = getComputedStyle(parent.querySelector(".folded-n")).color;
  return count === seen("var(--accent)") ? "ok" : `count ${count}`;
}

check().then(report, (error) => report(String(error)));
