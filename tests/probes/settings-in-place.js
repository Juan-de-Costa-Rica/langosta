// Settings: a choice, a new topic and its removal each redraw the page in its place, with the scroll, focus and search kept.
import { report, until, wait } from "./common.js";

await until(() => document.querySelector(".set-topic"));
await document.fonts.ready;
window.still = true;
const said = [];
const expect = (what, right) => { if (!right) said.push(what); };
const byText = (text) => [...document.querySelectorAll("button")].find((button) => button.textContent === text);
const redrawn = async (act) => {
  const old = document.querySelector("main");
  act();
  expect("the old page takes clicks while it saves", old.inert);
  await until(() => !old.isConnected);
  await wait(50);
  expect("the page is not drawn anew", !old.isConnected && !document.querySelector("main").inert);
};

const search = document.querySelector(".find-sub input");
search.value = "linux";
search.dispatchEvent(new Event("input"));
byText("Strict").scrollIntoView({ block: "center" });
byText("Strict").focus();
const top = scrollY;
await redrawn(() => byText("Strict").click());
expect("the choice does not show", byText("Strict").classList.contains("on") && !byText("Normal").classList.contains("on"));
expect(`the page moved from ${top} to ${scrollY}`, Math.abs(scrollY - top) < 3);
expect("the focus is lost", document.activeElement === byText("Strict"));
expect("the search is lost", document.querySelector(".find-sub input").value === "linux");

const count = document.querySelectorAll(".set-topic").length;
const add = document.querySelector(".add-topic");
add.querySelector("input").value = "Boats";
await redrawn(() => add.requestSubmit());
expect("no new topic", document.querySelectorAll(".set-topic").length === count + 1);
await redrawn(() => { byText("Remove").click(); byText("Remove")?.click(); });
expect("not one topic less", document.querySelectorAll(".set-topic").length === count);
expect("the page reloaded", window.still);
report(said.join("; ") || "ok");
