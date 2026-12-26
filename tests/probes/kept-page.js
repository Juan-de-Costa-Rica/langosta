// The page of kept posts: every clipping is pinned, the search leaves what fits, and one that is let go comes back.

import { report, until, wait } from "./common.js";

async function check() {
  await until(() => document.querySelector(".cutting"));
  await wait(300);
  const cards = () => [...document.querySelectorAll(".cutting:not([hidden])")];
  const all = cards().length;
  if (all !== 10) return `${all} clippings`;
  const wide = new Set(cards().map((card) => card.style.left)).size;
  if (wide !== (innerWidth > 900 ? 3 : 1)) return `${wide} columns`;
  const box = document.querySelector(".find-kept");
  const find = (words) => { box.value = words; box.dispatchEvent(new Event("input")); };
  find("harbor bridge");
  if (cards().length !== 1) return `the search leaves ${cards().length}`;
  find("zebra");
  if (cards().length || document.querySelector(".none-found").hidden) return "a search without a find says nothing";
  find("");
  if (cards().length !== all) return "the clippings do not come back after a search";
  const [first] = cards();
  const button = first.querySelector(".keep");
  button.click();
  await wait(300);
  if (!first.classList.contains("dropped") || !first.isConnected) return "a post that is let go leaves at once";
  button.click();
  await wait(300);
  const kept = await (await fetch("/kept.json")).json();
  return !first.classList.contains("dropped") && kept.posts.length === all ? "ok" : "it does not come back";
}

check().then(report, (error) => report(String(error)));
