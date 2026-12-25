// A page without text for us (example.com/shows-itself): its summary first, its own page only after a click, and back.

import { appModule, report, until, wait } from "./common.js";

// The article is on the page twice, beside the comments and above them; one of the two is out of sight.
const visible = (selector) => [...document.querySelectorAll(`${document.body.matches(".m-stack") ? ".inline-src" : ".src"} ${selector}`)].find((element) => element.offsetHeight);

async function check() {
  const button = await until(() => visible(".read-here"));
  if (!button) return "no button";
  if (!visible(".ar-body")?.textContent.startsWith("Every pier")) return "no summary";
  if (document.querySelector("iframe")) return "the site's page before the click";
  button.click();
  await wait(200);
  const page = visible("iframe.site-page");
  if (!page || page.src !== "https://example.com/shows-itself") return "no page after the click";
  if (page.sandbox.contains("allow-top-navigation") || page.referrerPolicy !== "no-referrer") return "the page may do too much";
  if (visible(".ar-body")) return "the start stays beside the page";
  const { pausePlayers } = await appModule("video.js");
  pausePlayers(); // as when the source is folded or another one is picked
  await wait(200);
  return document.querySelector("iframe") || !visible(".ar-body") ? "the start does not come back" : "ok";
}

check().then(report, (error) => report(String(error)));
