// "All posts" goes back to the list this tab came from, which the browser still holds as it was left.

/** For a click on a link to the list. The link itself loads a new one when no list is behind this page, or the browser cannot tell. */
export function goBackToList(event) {
  if (event.ctrlKey || event.metaKey || event.shiftKey || !window.navigation?.currentEntry) return;
  const earlier = navigation.entries().slice(0, navigation.currentEntry.index);
  const list = earlier.findLast(({ url }) => url && new URL(url).pathname === "/");
  if (!list) return;
  event.preventDefault();
  const { committed, finished } = navigation.traverseTo(list.key);
  finished.catch(() => {});
  // Only when the browser dropped that page: an interrupted trip means the reader went elsewhere.
  committed.catch((error) => { if (error.name === "InvalidStateError") location.href = "/"; });
}
