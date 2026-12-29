// The "no such page" and error pages.

import { data, el, mastMark } from "./dom.js";

/** The masthead over what there is to say. */
function show(...said) {
  document.body.append(el("main", { class: "home-wrap" },
    el("header", { class: "home-head" }, el("div", { class: "masthead" }, el("h1", {}, el("a", { href: "/hn/", title: "All posts" }, mastMark(), data.name)))),
    el("section", { class: "finished" }, el("div", { class: "fin-rule" }), ...said)));
}

function allPosts() {
  return el("a", { class: "th-back", href: "/hn/" }, "‹ All posts");
}

/** A Reddit address with no page here (a sub, a user, a search) is offered on Reddit. */
export function notFoundPage() {
  const onReddit = /^\/(r|u|user|message|submit|search)([/?]|$)/.test(data.path || "");
  const redditLink = () => el("a", { class: "th-back", href: "https://www.reddit.com" + data.path, target: "_blank", rel: "noopener noreferrer" }, "Open it on Reddit ↗");
  show(el("h2", {}, "There is no page here."),
    onReddit ? el("p", { class: "muted" }, "Posts open here. Subs, users and search do not yet.") : "",
    onReddit ? el("p", {}, redditLink()) : "",
    el("p", {}, allPosts()));
}

export function errorPage() {
  show(el("h2", {}, "This page could not load."),
    el("p", { class: "muted" }, data.error || ""),
    data.refused && data.session.can_change
      ? el("p", { class: "muted" }, data.session.missing ? "Reddit may be turning away visitors without a login. " : "If no post opens, the Reddit session may have ended. ",
        el("a", { class: "th-back", href: "/hn/settings#reddit-and-backup" }, "Reddit login")) : "",
    el("p", {}, data.retry ? el("a", { class: "th-back", href: data.retry }, "Try again") : "", "  ", allPosts()));
}
