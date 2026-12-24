// The full-size picture viewer over a page.

import { closeOnBack } from "./back-closes.js";
import { el, reveal } from "./dom.js";
import { sign } from "./icons.js";

/** Click toggles fit and full size; zoomed, the mouse pans. Esc, ✕ or Back closes. */
export function lightbox(src) {
  const image = el("img", { src, alt: "" });
  const stage = el("div", { class: "lb-stage" }, image);
  const box = el("div", { class: "lb", onclick: (e) => { if (e.target === box) close(); } },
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
    isClosed();
  }
  const isClosed = closeOnBack(close);
  document.addEventListener("keydown", onKey);
  document.body.append(box);
  reveal(image);
}
