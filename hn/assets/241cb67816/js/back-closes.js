// What covers the page, such as a picture in full size, closes with the browser's Back button, as people expect on a phone.

const open = [];  // what Back closes, the newest last

/** How many covers the current step of the browser's history stands for. */
const depth = () => history.state?.covers || 0;

// Covers do not survive a reload, so their steps are left behind.
if (depth()) history.go(-depth());

addEventListener("popstate", () => {
  while (open.length > depth()) open.pop()();
  if (depth() > open.length) history.go(open.length - depth()); // Forward, to something that is closed
});

/** Back calls `close` from now on. Returns what to call once it is closed another way. */
export function closeOnBack(close) {
  open.push(close);
  history.pushState({ covers: open.length }, "");
  return () => {
    const at = open.indexOf(close);
    if (at < 0) return;
    open.splice(at, 1);
    history.back();
  };
}
