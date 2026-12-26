// The full-size picture viewer over a page.

import { closeOnBack } from "./back-closes.js";
import { el, reveal } from "./dom.js";
import { sign } from "./icons.js";

/** Click toggles fit and full size; zoomed, the mouse pans. Esc, ✕, Back or a click beside the picture closes. The page behind takes no keys. */
export function lightbox(src) {
  const image = el("img", { src, alt: "" });
  const stage = el("div", { class: "lb-stage" }, image);
  const box = el("div", { class: "lb", role: "dialog", "aria-modal": "true", "aria-label": "The picture in full size", onclick: (e) => { if (e.target === stage) close(); } },
    el("div", { class: "lb-bar" }, el("span", {}, "Click to zoom · Esc to close"), el("a", { href: src, target: "_blank" }, "Open original"),
      el("button", { "aria-label": "Close", title: "Close (Esc)", onclick: () => close() }, sign("close"))),
    stage);
  image.addEventListener("click", (e) => {
    const zoom = !box.classList.contains("zoom");
    box.classList.toggle("zoom", zoom);
    if (!zoom) return;
    const rect = image.getBoundingClientRect();
    requestAnimationFrame(() => {
      stage.scrollLeft = ((e.clientX - rect.left) / rect.width) * stage.scrollWidth - stage.clientWidth / 2;
      stage.scrollTop = ((e.clientY - rect.top) / rect.height) * stage.scrollHeight - stage.clientHeight / 2;
    });
  });
  stage.addEventListener("mousemove", (e) => {
    if (!box.classList.contains("zoom")) return;
    stage.scrollLeft = (e.clientX / stage.clientWidth) * (stage.scrollWidth - stage.clientWidth);
    stage.scrollTop = (e.clientY / stage.clientHeight) * (stage.scrollHeight - stage.clientHeight);
  });
  const onKey = (e) => { if (e.key === "Escape") close(); };
  function close() {
    box.remove();
    document.removeEventListener("keydown", onKey);
    behind.forEach((part) => { part.inert = false; });
    focused?.focus({ preventScroll: true });
    isClosed();
  }
  const isClosed = closeOnBack(close);
  document.addEventListener("keydown", onKey);
  const focused = document.activeElement;
  const behind = [...document.body.children].filter((part) => !part.inert);
  behind.forEach((part) => { part.inert = true; });
  document.body.append(box);
  box.querySelector("button").focus();
  reveal(image);
}
