// The bookmark of a post: a click keeps it and says where it went, the key k lets it go.

import { report, until, wait } from "./common.js";

async function check() {
  const button = await until(() => document.querySelector(".bar .keep"));
  const isKept = () => button.getAttribute("aria-pressed") === "true";
  if (!button || isKept()) return "no empty bookmark";
  button.click();
  const link = await until(() => document.querySelector(".set-toast a"));
  if (!isKept() || link?.pathname !== "/kept") return "it does not say where the post went";
  const kept = await (await fetch("/kept.json")).json();
  if (kept.posts.length !== 1) return `${kept.posts.length} posts are kept`;
  document.dispatchEvent(new KeyboardEvent("keydown", { key: "k", bubbles: true }));
  if (document.querySelector(".set-toast")) return "it still says that the post is kept";
  await wait(400);
  const left = await (await fetch("/kept.json")).json();
  return !isKept() && left.posts.length === 0 ? "ok" : "the key k does not let it go";
}

check().then(report, (error) => report(String(error)));
