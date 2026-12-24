// A GIF in a comment stands still. A click plays it in place, the next one stops it, and the viewer stays shut. One that is gone says so.
import { report, until } from "./common.js";

const asked = (part) => performance.getEntriesByType("resource").filter(({ name }) => new URL(name).pathname.startsWith(part)).length;

async function check() {
  const gif = await until(() => document.querySelector(".cm-body .gif"));
  if (!gif) return "no GIF";
  gif.scrollIntoView({ block: "center" });
  const still = gif.querySelector("img");
  if (!await until(() => still.naturalWidth)) return "no still";
  if (asked("/img/dance.gif")) return "the whole GIF came without a click";
  gif.click();
  if (!await until(() => gif.matches(".playing:not(.loading)"))) return "it does not play";
  if (gif.getAttribute("aria-label") !== "Stop the GIF" || !asked("/img/dance.gif")) return "it plays without its file";
  gif.click();
  if (gif.querySelector(".moving") || gif.matches(".playing")) return "it does not stop";
  if (document.querySelector(".lb")) return "the viewer opened";
  const broken = [...document.querySelectorAll(".cm-body .gif")].find((one) => /broken/.test(one.querySelector("img").src));
  broken.scrollIntoView({ block: "center" });
  broken.click();
  if (!await until(() => broken.querySelector(".gif-mark.failed")) || broken.matches(".playing, .loading")) return "a GIF that breaks off waits forever";
  if (!broken.closest("a")?.textContent.includes("The harbor")) return "a link lost its words";
  return await until(() => /did not load/.test(document.querySelector(".cm-body:not(:has(.gif)) .muted")?.textContent)) ? "ok" : "the lost one says nothing";
}

check().then(report, (error) => report(String(error)));
