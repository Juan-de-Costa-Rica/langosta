// Settings: subs come last, their topics are folded, and the search opens the topics that match.
import { appModule, report, until } from "./common.js";

const { data } = await appModule("dom.js");
await until(() => document.querySelector(".set-topic"));
const open = () => [...document.querySelectorAll(".set-topic")].filter((topic) => topic.querySelector(".sub-line")?.checkVisibility());
const shown = () => [...document.querySelectorAll(".sub-line")].filter((line) => line.checkVisibility());
const box = document.querySelector(".find-sub input");
const find = (word) => { box.value = word; box.dispatchEvent(new Event("input")); };
const said = [];
const expect = (what, right) => { if (!right) said.push(what); };

expect("subs are not last", document.querySelector("main > section:last-of-type").id === "topics-and-subs");
expect("a topic starts open", open().length === 0);
const fold = document.querySelector(".topic-name");
fold.click();
expect("a click does not open one topic", open().length === 1 && fold.getAttribute("aria-expanded") === "true");
expect("the open topic is forgotten", sessionStorage.getItem("open-topics") === data.topics[0].key);
fold.click();
expect("a second click does not fold it", open().length === 0);
document.querySelector(".topic-places").click();
expect("a click on the places opens the topic", open().length === 0);
const line = data.subs.find((sub) => sub.topic === data.topics[0].key && !sub.off);
const count = document.querySelector(".topic-state").textContent;
document.querySelector(`[aria-label="r/${line.sub}"]`).click();
await until(() => document.querySelector(".topic-state").textContent !== count, 10);
expect("the count of subs that are on stays old", document.querySelector(".topic-state").textContent !== count);
const wanted = data.subs.at(-1).sub;
find("r/" + wanted.toUpperCase());
expect("the search misses a sub", shown().some((line) => line.textContent.includes(wanted)) && shown().length < data.subs.length);
find("nosuchsub");
expect("no word about an empty search", shown().length === 0 && document.querySelector(".find-sub p").textContent !== "");
find("");
expect("topics stay open after the search", open().length === 0 && document.querySelectorAll(".set-topic").length === data.topics.length);
report(said.join("; ") || "ok");
