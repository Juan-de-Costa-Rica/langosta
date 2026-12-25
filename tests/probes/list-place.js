// A list that is left keeps its place in the tab's history, for a browser that has to load it again.

import { report, until } from "./common.js";

async function check() {
  await until(() => document.querySelector(".row"));
  history.replaceState({ covers: 0 }, "");
  scrollTo({ top: 300, behavior: "instant" });
  dispatchEvent(new PageTransitionEvent("pagehide"));
  return history.state?.top === 300 && history.state.covers === 0 ? "ok" : JSON.stringify(history.state);
}

check().then(report, (error) => report(String(error)));
