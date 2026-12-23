// Every control has a name that a screen reader can say, and the page has its landmarks.
import { report, until, wait } from "./common.js";

const NAMED = "a[href], button, input:not([hidden]), select, summary";
const nameOf = (e) => [e.getAttribute("aria-label"), ...[...(e.labels || [])].map((label) => label.textContent), e.textContent].find((name) => /[\p{L}\p{N}]/u.test(name || ""));

await until(() => document.querySelector("main"));
await wait(1200);
const unnamed = [...document.querySelectorAll(NAMED)].filter((e) => !e.closest("[aria-hidden=true]") && !nameOf(e));
report(unnamed.length ? "no name: " + [...new Set(unnamed.map((e) => `${e.tagName}.${e.className}`))].join(", ")
  : document.querySelectorAll("h1").length !== 1 ? "not one h1" : "ok");
