// Post and comment bodies. The server sanitizes them by an allow-list, so their HTML is safe to insert.

import { el } from "./dom.js";
import { gifPicture, isGif } from "./gif.js";
import { lightbox } from "./lightbox.js";

/** Reddit's own paths that have no page here: a sub, a person, a form. Posts open here. */
const ONLY_ON_REDDIT = /^\/(?!\w+\/[\w-]+\/(comments|gallery|s)\/)(r|u|user|message|submit|search)([/?]|$)/;

/** A body as an element, with pictures opening the viewer, GIFs standing still and outside links a new tab. */
export function richText(className, html) {
  const element = el("div", { class: className }, withStills(html));
  const openOnClick = (target, url) => target.addEventListener("click", (e) => {
    e.preventDefault();
    lightbox(url);
  });
  element.querySelectorAll("img:not(.gif > img)").forEach((image) => openOnClick(image.closest("a") || image, image.src));
  element.querySelectorAll("a[href^='/']").forEach((link) => {
    if (ONLY_ON_REDDIT.test(link.getAttribute("href"))) link.href = "https://www.reddit.com" + link.getAttribute("href");
  });
  element.querySelectorAll("a[href^='http']").forEach((link) => { link.target = "_blank"; link.rel = "noopener"; });
  element.querySelectorAll("a[href]").forEach((link) => {
    if (/\.(png|jpe?g|gif|webp)(\?|$)/i.test(link.href) && !link.querySelector("img")) openOnClick(link, link.href);
  });
  return element;
}

/** The parts of a body, each GIF as a still. In a template no picture loads, so the whole GIF is not fetched. */
function withStills(html) {
  const { content } = parsed(html);
  for (const image of content.querySelectorAll("img")) {
    const src = image.getAttribute("src");
    if (!isGif(src)) continue;
    const link = image.closest("a");
    const isAllOfIt = link && !link.textContent.trim() && link.querySelectorAll("img").length === 1;
    (isAllOfIt ? link : image).replaceWith(gifPicture(src));
  }
  return content;
}

function parsed(html) {
  const template = document.createElement("template");
  template.innerHTML = html;
  return template;
}

/** The text of a body, entities decoded, blocks separated by a space. */
export function plainText(html) {
  const { content } = parsed(html.replace(/<\/(p|li|blockquote|h[1-6]|pre|td)>/g, "$& ").replace(/<br>/g, " "));
  return content.textContent.replace(/\s+/g, " ").trim();
}
