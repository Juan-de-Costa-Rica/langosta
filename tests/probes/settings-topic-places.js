// Settings: a topic with more subs than places says so and raises them, and a topic goes with its subs after one question.
import { report, until, wait } from "./common.js";

await until(() => document.querySelector(".set-topic"));
const said = [];
const expect = (what, right) => { if (!right) said.push(what); };
const first = () => document.querySelector(".set-topic");
const crowd = () => first().querySelector(".topic-crowd");
const places = () => Number(first().querySelector(".step-n").textContent);
const saved = async () => JSON.parse(new DOMParser().parseFromString(await (await fetch("/settings")).text(), "text/html").getElementById("data").textContent);

const subs = Number(first().querySelector(".topic-state").textContent.match(/(\d+) of/)[1]);
const key = (await saved()).topics[0].key;
for (let i = 0; i < 15 && places() >= subs; i++) first().querySelector('[aria-label="Less"]').click();
expect("no line about a crowded topic", crowd().checkVisibility() && crowd().textContent.startsWith(`${subs} subs share ${places()} place`));
crowd().querySelector("button").click();
expect("the places are not raised", places() === subs && !crowd().checkVisibility());
await wait(600);
expect("the server has the old places", (await saved()).places.slots[key] === subs);

const count = document.querySelectorAll(".set-topic").length;
const name = first().querySelector(".topic-name");
const remove = () => [...first().querySelectorAll("button")].find((button) => button.textContent === "Remove topic");
expect("a folded topic offers to go", !remove().checkVisibility());
name.click();
const asked = [];
window.confirm = (question) => { asked.push(question); return true; };
const old = document.querySelector("main");
remove().click();
await until(() => !old.isConnected);
expect(`asked ${asked}`, asked.length === 1 && asked[0].startsWith(`Remove ${name.textContent} and its ${subs} subs?`));
expect("the topic stays", document.querySelectorAll(".set-topic").length === count - 1 && (await saved()).topics.every((topic) => topic.key !== key));
report(said.join("; ") || "ok");
