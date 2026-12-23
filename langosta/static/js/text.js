// Post and comment bodies. The server sanitizes them by an allow-list, so their HTML is safe to insert.

import { el } from "./dom.js";
import { lightbox } from "./lightbox.js";

/** A body as an element, with pictures opening the viewer and outside links a new tab. */
export function richText(className, html) {
  const element = el("div", { class: className });
  element.innerHTML = html;
  const openOnClick = (target, url) => target.addEventListener("click", (e) => {
    e.preventDefault();
    lightbox(url);
  });
  element.querySelectorAll("img").forEach((image) => openOnClick(image.closest("a") || image, image.src));
  element.querySelectorAll("a[href^='http']").forEach((link) => { link.target = "_blank"; link.rel = "noopener"; });
  element.querySelectorAll("a[href]").forEach((link) => {
    if (/\.(png|jpe?g|gif|webp)(\?|$)/i.test(link.href) && !link.querySelector("img")) openOnClick(link, link.href);
  });
  return element;
}

/** The text of a body, entities decoded, blocks separated by a space. */
export function plainText(html) {
  const element = document.createElement("div");
  element.innerHTML = html.replace(/<\/(p|li|blockquote|h[1-6]|pre|td)>/g, "$& ").replace(/<br>/g, " ");
  return element.textContent.replace(/\s+/g, " ").trim();
}
