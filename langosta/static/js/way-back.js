// "All posts" goes back to the list this tab came from, which the browser still holds as it was left.

const TRIP_MS = 600; // a step back that has not left the page by then leads nowhere

/** For a click on a link to the list. The link itself loads a new one when no list is behind this page, or the browser cannot tell. */
export function goBackToList(event) {
  if (event.ctrlKey || event.metaKey || event.shiftKey) return;
  const list = event.currentTarget.href;
  if (!window.navigation?.currentEntry) return stepBack(event, list);
  const earlier = navigation.entries().slice(0, navigation.currentEntry.index);
  const entry = earlier.findLast(({ url }) => url && new URL(url).pathname === new URL(list).pathname);
  if (!entry) return;
  event.preventDefault();
  const { committed, finished } = navigation.traverseTo(entry.key);
  finished.catch(() => {});
  // Only when the browser dropped that page: an interrupted trip means the reader went elsewhere.
  committed.catch((error) => { if (error.name === "InvalidStateError") location.href = list; });
}

/** Safari before 26.2 cannot look at the tab's history, only at the page that led here. */
function stepBack(event, list) {
  if (document.referrer !== list || history.length < 2) return;
  event.preventDefault();
  const timer = setTimeout(() => { location.href = list; }, TRIP_MS);
  addEventListener("pagehide", () => clearTimeout(timer), { once: true });
  history.go(-1 - (history.state?.covers || 0)); // past the steps of back-closes.js
}
