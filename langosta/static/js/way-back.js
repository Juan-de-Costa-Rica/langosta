// "All posts" goes back to the list this tab came from, which the browser still holds as it was left.

import { session } from "./storage.js";

const KEY = "steps";

/** Count how many pages lie between this one and the list in the tab's history. The list is 0. */
export function countSteps(isList) {
  let steps = isList ? 0 : history.state?.steps;
  if (steps === undefined) {
    const before = session.getItem(KEY);
    // Without one of our own pages before it, this page may follow any other site.
    steps = before === null || !document.referrer.startsWith(location.origin + "/") ? null : Number(before) + 1;
  }
  history.replaceState({ ...history.state, steps }, "");
  const remember = () => (steps === null ? session.removeItem(KEY) : session.setItem(KEY, steps));
  remember();
  addEventListener("pageshow", remember);
}

/** For a click on a link to the list. Without a list behind this page, the link loads one. */
export function goBackToList(event) {
  const steps = history.state?.steps;
  if (!steps || history.length <= steps || event.ctrlKey || event.metaKey || event.shiftKey) return;
  event.preventDefault();
  history.go(-steps);
}
