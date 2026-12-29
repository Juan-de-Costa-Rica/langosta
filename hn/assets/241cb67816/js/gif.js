// GIFs. They stand still, as their first picture, until a click plays one; the next click stops it.

import { el, pressable } from "./dom.js";
import { lightbox } from "./lightbox.js";

/** Whether an address is a GIF that comes through our server, which can cut out its first picture. */
export function isGif(src) {
  const { origin, pathname } = new URL(src, location.href);
  return origin === location.origin && (/^\/(img|preview)\/.*\.gif$/i.test(pathname) || pathname.startsWith("/giphy/"));
}

/** The address of a picture that stands still. */
export function stillOf(src) {
  if (!isGif(src)) return src;
  const { pathname, search } = new URL(src, location.href);
  return "/still" + pathname + search;
}

/** A GIF as a button that starts and stops it. */
export function gifPicture(src, { className = "", play = false } = {}) {
  const mark = el("span", { class: "gif-mark", "aria-hidden": "true" }); // its word is in the styles, where "Find in comments" does not see it
  const still = el("img", { src: stillOf(src), alt: "", loading: "lazy", onerror: () => button.replaceWith(el("span", { class: `muted ${className}`.trim() }, "[This GIF did not load]")) });
  const button = el("button", { class: `gif ${className}`.trim(), type: "button", onclick: toggle }, still, mark);
  let moving = null;
  const tell = () => {
    button.classList.toggle("playing", Boolean(moving));
    button.setAttribute("aria-label", moving ? "Stop the GIF" : "Play the GIF");
  };

  function toggle(event) {
    event?.preventDefault(); // it may stand in a link
    if (moving) {
      moving.remove();
      moving = null;
    } else {
      // Over the still, so the page keeps its shape and the picture moves as soon as it can.
      moving = el("img", { class: "moving", src, alt: "", onload: () => button.classList.remove("loading"),
        onerror: () => { toggle(); mark.classList.add("failed"); } });
      button.append(moving);
    }
    button.classList.toggle("loading", Boolean(moving));
    mark.classList.remove("failed");
    tell();
  }

  tell();
  if (play) toggle();
  return button;
}

/** A picture that opens the viewer, or a GIF that plays in place. */
export function picture(src, className = "", { play = false } = {}) {
  return isGif(src) ? gifPicture(src, { className, play }) : el("img", { class: className || null, src, alt: "", ...pressable("The picture in full size", () => lightbox(src)) });
}
