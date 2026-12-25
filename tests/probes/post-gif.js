// The page of a GIF: with a light video, a player that waits for a click; else the GIF itself, standing still.
import { report, until } from "./common.js";

async function check() {
  const isListed = location.pathname.endsWith("gif1");
  const button = await until(() => document.querySelector(isListed ? ".clip-play" : ".gif"));
  if (!button || button.getAttribute("aria-label") !== "Play the GIF") return "nothing to play";
  if (isListed) return document.querySelector(".clip video").poster.includes("format=png8") ? "ok" : "no still";
  if (performance.getEntriesByType("resource").some(({ name }) => new URL(name).pathname === "/img/dance.gif")) return "the whole GIF came without a click";
  const shown = await until(() => [...document.querySelectorAll(".gif")].find((gif) => gif.offsetParent && !gif.closest("[inert]")));
  if (!shown) return "no GIF on screen to click";
  shown.click();
  return await until(() => shown.matches(".playing:not(.loading)")) ? "ok" : "it does not play";
}

check().then(report, (error) => report(String(error)));
