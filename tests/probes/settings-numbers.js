// Settings: fast clicks on - and + change the number at once, all count, and never reload the page.
import { report, until, wait } from "./common.js";

const places = async () => JSON.parse(new DOMParser().parseFromString(await (await fetch("/settings")).text(), "text/html").getElementById("data").textContent).places;
const steppers = await until(() => document.querySelectorAll(".stepper").length > 3 && document.querySelectorAll(".stepper"));
const setting = [...document.querySelectorAll(".set-row")].find((row) => row.textContent.includes("From Popular")).querySelector(".stepper");
const topic = document.querySelectorAll(".topic-places .stepper");
const number = (stepper) => Number(stepper.querySelector(".step-n").textContent);
const press = (stepper, name, times) => { for (let i = 0; i < times; i++) stepper.querySelector(`[aria-label="${name}"]`).click(); };
const said = [];
const expect = (what, right) => { if (!right) said.push(what); };

let saves = 0;
const send = window.fetch;
window.fetch = (path, options) => { if (options?.method === "POST") saves += 1; return send(path, options); };
window.still = true;
press(setting, "More", 10);
expect("the number waits for the server", number(setting) === 10);
await wait(20);
press(setting, "Less", 5);
press(topic[0], "More", 3);
press(topic[1], "Less", 2);
const wanted = [number(setting), number(topic[0]), number(topic[1])];
const cap = () => Number(document.querySelector(".hero-n b").textContent);
await until(() => document.querySelector(".set-toast"));
await wait(300);
const now = await places();
const keys = Object.keys(now.slots);
expect(`the server has ${[now.popular, now.slots[keys[0]], now.slots[keys[1]]]}, not ${wanted}`, String([now.popular, now.slots[keys[0]], now.slots[keys[1]]]) === String(wanted));
expect("the count of places stays old", cap() === now.cap);
expect(`${saves} saves for 20 clicks`, saves > 0 && saves < 5);
expect("the page reloaded", window.still && steppers[0].isConnected);
report(said.join("; ") || "ok");
