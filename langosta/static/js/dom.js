// The base of every page: the server's JSON, DOM building without HTML strings, and small formatting helpers.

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

/** Put the unread count in the tab icon, or a check mark at zero. */
export function setTabIcon(count) {
  const label = count > 0 ? String(count) : "✓";
  const size = label.length > 1 ? 34 : 40;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#d9412b"/>`
    + `<text x="32" y="45" text-anchor="middle" font-family="Inter, Arial, sans-serif" font-weight="800" font-size="${size}" fill="#fff">${label}</text></svg>`;
  const link = document.querySelector("link[rel=icon]");
  if (link) link.href = "data:image/svg+xml," + encodeURIComponent(svg);
}

/** The nearest parent of `element` that scrolls, else the page. */
export function scrollerOf(element) {
  for (let parent = element.parentElement; parent; parent = parent.parentElement) {
    const overflow = getComputedStyle(parent).overflowY;
    if ((overflow === "auto" || overflow === "scroll") && parent.scrollHeight > parent.clientHeight) return parent;
  }
  return document.scrollingElement;
}
