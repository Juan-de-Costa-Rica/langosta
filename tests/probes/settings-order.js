// Settings: a topic moves by drag and by arrow keys, fast moves all count, Escape puts it back, and nothing reloads.
import { report, until, wait } from "./common.js";

const names = () => [...document.querySelectorAll(".set-topic .topic-name")].map((name) => name.textContent);
const saved = async () => (await (await fetch("/settings.json")).json());
const onPage = async () => { const list = await saved(); return list.topics.map((topic) => topic.name); };
const grip = (name) => document.querySelector(`[aria-label="Move ${name}"]`);
const said = [];
const same = (what, got, want) => { if (String(got) !== String(want)) said.push(`${what}: ${got}, not ${want}`); };

await until(() => document.querySelector(".topic-grip"));
window.still = true;
Element.prototype.setPointerCapture = () => {}; // a pointer made here cannot be captured
const start = names();
const [a, b, c, ...rest] = start;
const main = document.querySelector("main");

const point = (name, type, y) => grip(name).dispatchEvent(new PointerEvent(type, { bubbles: true, pointerId: 1, clientY: y }));
const middleOf = (name) => { const box = grip(name).getBoundingClientRect(); return box.top + box.height / 2; };
grip(b).scrollIntoView({ block: "center" });

point(a, "pointerdown", middleOf(a));
point(a, "pointermove", middleOf(c));
same("while dragged", names(), [b, c, a, ...rest]);
document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
same("after Escape", names(), start);
await wait(200);
same("Escape saves nothing", (await saved()).places.own_order, false);

point(a, "pointerdown", middleOf(a));
point(a, "pointermove", middleOf(c));
point(a, "pointerup", 0);
for (let i = 0; i < 50 && !(await saved()).places.own_order; i++) await wait(100);
same("dragged, on the server", await onPage(), [b, c, a, ...rest]);

await wait(200);
grip(a).focus();
for (const key of ["ArrowDown", "ArrowUp", "ArrowUp", "ArrowUp"]) document.activeElement.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
same("the focus", document.activeElement === grip(a), true);
await wait(700);
same("four fast keys, on the server", await onPage(), start);
same("the words", document.querySelector(".set-toast")?.textContent.includes(`${a} is number 1`), true);
same("the same page", main.isConnected, true);

point(b, "pointerdown", middleOf(b));
grip(b).dispatchEvent(new PointerEvent("lostpointercapture"));
same("a press that ends elsewhere lets go", document.querySelector(".dragged"), null);

document.querySelector(".topic-order button").click();
await until(() => !main.isConnected);
same("most read first", (await saved()).places.own_order, false);
same("reloaded", !window.still, false);

window.fetch = () => new Promise(() => {}); // a save that takes long
grip(names()[0]).dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true }));
const leave = new MouseEvent("click", { bubbles: true, cancelable: true });
document.querySelector(".set-head a.th-back").dispatchEvent(leave);
same("the way to the list waits for the save", leave.defaultPrevented, true);
report(said.join("; ") || "ok");
