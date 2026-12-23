// The "no such page" and error pages.

import { data, el } from "./dom.js";

function allPosts() {
  return el("a", { class: "th-back", href: "/" }, "‹ All posts");
}

/** A Reddit address with no page here (a sub, a user, a search) is offered on Reddit. */
export function notFoundPage() {
  const onReddit = /^\/(r|u|user|search)([/?]|$)/.test(data.path || "");
  const redditLink = () => el("a", { class: "th-back", href: "https://www.reddit.com" + data.path, target: "_blank", rel: "noopener noreferrer" }, "Open it on Reddit ↗");
  document.body.append(el("main", { class: "done" },
    el("div", { class: "done-mark" }, "–"),
    el("h2", {}, "There is no page here."),
    onReddit ? el("p", { class: "muted" }, "Posts open here. Subs, users and search do not yet.") : "",
    onReddit ? el("p", {}, redditLink()) : "",
    el("p", {}, allPosts())));
}

export function errorPage() {
  document.body.append(el("main", { class: "done" },
    el("div", { class: "done-mark" }, "!"),
    el("h2", {}, "This page could not load."),
    el("p", { class: "muted" }, data.error || ""),
    data.refused && data.session.can_change
      ? el("p", { class: "muted" }, data.session.missing ? "Reddit may be turning away visitors without a login. " : "If no post opens, the Reddit session may have ended. ",
        el("a", { class: "th-back", href: "/settings#reddit-and-backup" }, "Reddit login")) : "",
    el("p", {}, data.retry ? el("a", { class: "th-back", href: data.retry }, "Try again") : "", "  ", allPosts())));
}
