// "All posts" steps back to the list that its link names: the demo and the paper have theirs in a folder, under a front page.

import { appModule, report } from "./common.js";

async function check() {
  const { goBackToList } = await appModule("way-back.js");
  let wentTo = "";
  const click = (href) => {
    wentTo = "";
    const link = Object.assign(document.createElement("a"), { href });
    link.addEventListener("click", (event) => { goBackToList(event); wentTo ||= event.defaultPrevented ? "nowhere" : "the link"; event.preventDefault(); });
    link.click();
    return wentTo;
  };
  const tab = (entries) => Object.defineProperty(window, "navigation", { configurable: true, value: entries && {
    currentEntry: { index: entries.length },
    entries: () => entries.map((path) => ({ url: location.origin + path, key: path })),
    traverseTo: (key) => { wentTo = key; return { committed: Promise.resolve(), finished: Promise.resolve() }; },
  } });
  tab(["/", "/hn/", "/hn/posts/1/"]);
  const paper = click("/hn/");
  const app = click("/");
  tab(["/", "/hn/posts/1/"]);
  const noList = click("/hn/");
  tab(undefined);
  const olderSafari = click("/hn/"); // and no page led here
  Object.defineProperty(document, "referrer", { value: location.origin + "/hn/" });
  history.pushState({ covers: 1 }, "");
  let steps = 0;
  history.go = (by) => { steps = by; dispatchEvent(new PageTransitionEvent("pagehide")); };
  const ledHere = click("/hn/");
  const said = [paper, app, noList, olderSafari, ledHere, steps].join();
  return said === "/hn/,/,the link,the link,nowhere,-2" ? "ok" : said;
}

check().then(report, (error) => report(String(error)));
