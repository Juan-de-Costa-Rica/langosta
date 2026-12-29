// The base of every page: the server's JSON, DOM building without HTML strings, and small formatting helpers.

import { local } from "./storage.js";

export const data = JSON.parse(document.getElementById("data").textContent);

export const topics = [...data.topics || []];

/** Take in newer data from the server, before the page is drawn anew. */
export function renew(fresh) {
  Object.assign(data, fresh);
  topics.splice(0, topics.length, ...data.topics || []);
}

/** The topic of a sub, ignoring case. A sub the reader does not follow has none, and is gray. */
export function topicOf(sub) {
  const name = (sub || "").toLowerCase();
  return topics.find((topic) => topic.subs.some((other) => other.toLowerCase() === name)) || { color: "var(--muted)" };
}

/** An element. `on*` attributes become listeners, false and null are skipped, strings become text. */
export function el(tag, attrs = {}, ...kids) {
  const element = document.createElement(tag);
  for (const [name, value] of Object.entries(attrs || {})) {
    if (value === undefined || value === null || value === false) continue;
    if (name.startsWith("on")) element.addEventListener(name.slice(2), value);
    else element.setAttribute(name, value);
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid === null || kid === undefined || kid === false || kid === "") continue;
    element.append(kid instanceof Node ? kid : String(kid));
  }
  return element;
}

/** "1 comment", "2,300 comments"; also for a number that Reddit has shortened, such as "1.7k". */
export function commentsSaid(count) {
  return `${(count || 0).toLocaleString()} ${String(count) === "1" ? "comment" : "comments"}`;
}

/** What makes a picture a button, for a finger, a mouse and the keyboard alike. */
export function pressable(label, onclick) {
  const onkeydown = (event) => {
    if (event.key !== "Enter" && event.key !== " ") return;
    event.preventDefault();
    onclick(event);
  };
  return { role: "button", tabindex: "0", "aria-label": label, onclick, onkeydown };
}

/** A colored sub label. `post.topic` overrides the topic looked up from the sub. */
export function chip(post, topic = topicOf(post.sub)) {
  return el("span", { class: "chip", style: `--c:${topic.color}` }, post.sub);
}

/** A style that shows the first of these pictures that loads, whatever characters the addresses hold; "" without any. */
export function pictureStyle(...urls) {
  const layers = urls.filter(Boolean).map((url) => `url("${url.replace(/["\\\n]/g, encodeURIComponent)}")`);
  return layers.length ? `background-image:${layers.join(",")}` : "";
}

/** "3 h 20 min" until an ISO time. */
export function until(iso) {
  const ms = Math.max(0, new Date(iso) - Date.now());
  const hours = Math.floor(ms / 3600e3);
  const minutes = Math.floor((ms % 3600e3) / 60e3);
  return hours ? `${hours} h ${minutes} min` : `${minutes} min`;
}

/** "3 h ago" since an ISO time. */
export function ago(iso) {
  const minutes = Math.floor(Math.max(0, Date.now() - new Date(iso)) / 60e3);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  if (minutes < 48 * 60) return `${Math.floor(minutes / 60)} h ago`;
  return `${Math.floor(minutes / (24 * 60))} d ago`;
}

/** The mark of a masthead. */
export function mastMark() {
  return el("img", { class: "mast-mark", src: new URL("../img/lobster-mark.svg", import.meta.url).href, alt: "" });
}

/** Let what was just opened come in softly. */
export function reveal(...elements) {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  for (const element of elements) element?.animate([{ opacity: 0, transform: "translateY(-4px)" }, { opacity: 1, transform: "none" }], { duration: 180, easing: "ease-out" });
}

/** Whether this device wants the count of unread posts on the tab; Settings changes it. */
export const tabCount = {
  isOn: () => local.getItem("tab-count") === "on",
  set: (on) => (on ? local.setItem("tab-count", "on") : local.removeItem("tab-count")),
};

let lobster = ""; // the icon that came with the page

/** The tab's icon: the lobster, or the count of unread posts for who wants it. */
export function setTabIcon(count) {
  const link = document.querySelector("link[rel=icon]");
  if (!link) return;
  lobster ||= link.href;
  if (!count || !tabCount.isOn()) { link.href = lobster; return; }
  const label = Math.min(count, 99); // three digits do not fit
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#d9412b"/>`
    + `<text x="32" y="45" text-anchor="middle" font-family="Inter, Arial, sans-serif" font-weight="800" font-size="${label > 9 ? 34 : 40}" fill="#fff">${label}</text></svg>`;
  link.href = "data:image/svg+xml," + encodeURIComponent(svg);
}

/** The nearest parent of `element` that scrolls, else the page. */
export function scrollerOf(element) {
  for (let parent = element.parentElement; parent; parent = parent.parentElement) {
    const overflow = getComputedStyle(parent).overflowY;
    if ((overflow === "auto" || overflow === "scroll") && parent.scrollHeight > parent.clientHeight) return parent;
  }
  return document.scrollingElement;
}
