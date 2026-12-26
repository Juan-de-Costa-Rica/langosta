// The address of the list's RSS feed, whole or one topic, with a button that copies it.

import { el, topics } from "./dom.js";
import { celebrate } from "./settings-toast.js";

const isThisComputerOnly = /^(localhost|127\.[\d.]+|\[::1\])$/.test(location.hostname);

export const feedHelp = () => "For a feed reader: this list, or one topic of it. A click there opens the post here."
  + (isThisComputerOnly ? ` If the reader runs somewhere else, put this computer's address in place of ${location.hostname}.` : "");

export function feedAddress() {
  const address = el("input", { type: "text", readonly: "", "aria-label": "Address of the feed", onfocus: () => address.select() });
  const pick = el("select", { "aria-label": "What the feed holds", onchange: () => show() },
    el("option", { value: "" }, "Whole list"), topics.map(({ key, name }) => el("option", { value: key }, name)));
  const show = () => { address.value = `${location.origin}/feed${pick.value && `/${pick.value}`}.xml`; };
  const copy = async () => {
    address.select();
    // Browsers hand out navigator.clipboard only over HTTPS, and most people run this without it.
    const isCopied = navigator.clipboard ? await navigator.clipboard.writeText(address.value).then(() => true, () => false) : document.execCommand("copy");
    if (isCopied) celebrate("Copied");
  };
  show();
  return el("div", { class: "feed-address" }, pick, address, el("button", { class: "tool", type: "button", onclick: copy }, "Copy"));
}
