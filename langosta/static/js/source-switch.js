// The row of sources on a story's card, one button for each page, video or text: a click shows it.

import { chip, data, el } from "./dom.js";
import { splitButton, storyColor, storyThread, subsOf } from "./story.js";
import { backToComments, foldHead, setFolded } from "./sources.js";
import { sourceFor, sourceLabel } from "./source-content.js";
import { closePlayers, pausePlayers } from "./video.js";

/** {row, inline, close} for a story with several sources, else null. `own` is the opened post's source (`ownSource`). */
export function sourceSwitch(page, own) {
  if (!data.story || !data.story.length) return null;
  const { split, talk, source } = page;
  const post = data.post;
  const first = { ...post, own: true, video: post.kind === "video", image: post.kind === "image" ? post.image : "" };
  const groups = groupBySource([first, ...data.story]);
  if (groups.length < 2) return null;
  const all = groups.map((posts) => posts[0]);
  const postsOf = (source) => groups[all.indexOf(source)];
  const pills = groups.map((posts) => sourceButton(posts, () => (posts[0] === current ? toggleShown() : show(posts[0]))));
  const row = el("div", { class: "post-row" }, ...pills);
  const pane = el("div", { class: "src-inner src-alt" });
  const inline = el("section", { class: "inline-src src-alt" });
  pane.hidden = inline.hidden = true;
  source.append(pane);
  let current = first;

  const isOwn = (source) => source === first;
  const section = () => (isOwn(current) ? own.inline : inline);
  // With no source of its own, the opened post is on screen anyway, as its text or card.
  const isShown = () => (isOwn(current) && !own.present) || split.state.open
    || (split.state.stacked && !section().classList.contains("folded"));
  const paint = () => pills.forEach((pill, i) => {
    const isPicked = all[i] === current && isShown();
    pill.classList.toggle("off", !isPicked);
    pill.setAttribute("aria-pressed", isPicked);
  });
  split.onApply = paint;
  own.onFold = paint;
  split.pickSource = () => {
    const other = all.find((candidate) => !isOwn(candidate));
    if (other) show(other);
  };

  function toggleShown() {
    if (isOwn(current) && !own.present) return;
    if (split.state.stacked && !split.state.open) setFolded(section(), isShown(), paint);
    else split.setOpen(!split.state.open);
  }

  function show(other) {
    pausePlayers();
    current = other;
    const ownPage = isOwn(other);
    // One source on screen at a time: the opened post's card, text and media step aside.
    talk.classList.toggle("alt-src", !ownPage);
    setHeadline(page, other.own ? post : other);
    source.firstChild.hidden = !ownPage;
    if (own.inline) own.inline.hidden = !ownPage;
    pane.hidden = inline.hidden = ownPage;
    if (ownPage) showOwn();
    else showOther(other);
  }

  /** Back to this post, as the page opened. */
  function showOwn() {
    if (!own.present) {
      split.state.hasSource = false;
      split.setOpen(false);
      return;
    }
    setFolded(own.inline, false, paint);
    if (!split.state.open && !split.state.stacked) split.setOpen(true);
  }

  async function showOther(other) {
    const { state } = split;
    // A closed pane opens; the stacked layout stays stacked.
    if (!state.hasSource || (!state.open && !state.stacked)) {
      state.hasSource = true;
      split.setOpen(state.open || !state.stacked);
    }
    setFolded(inline, false, paint);
    // The pane and the stacked copy each need their own elements.
    const fill = (make, label) => {
      closePlayers(pane);
      closePlayers(inline);
      pane.replaceChildren(backToComments(split), paneHead(postsOf(other)), ...make());
      inline.replaceChildren(foldHead(label, inline, paint, splitButton(...postsOf(other))), ...make());
    };
    const label = sourceLabel(other);
    fill(() => [el("div", { class: "ar-loading muted" }, `Loading ${label}…`)], label);
    try {
      const found = await sourceFor(other, storyThread);
      if (current === other) fill(found.make, found.label || label);
    } catch (error) {
      if (current === other) fill(() => [failure(other, error)], label);
    }
  }

  /** Show the opened post again and forget the others. */
  function close() {
    if (!isOwn(current)) show(first);
    closePlayers(inline);
    closePlayers(pane);
    pane.remove();
    split.onApply = own.onFold = () => {};
    split.pickSource = null;
  }

  paint();
  return { row, inline, close };
}

/** Posts that link one page are one source. The opened post's comes first. */
function groupBySource(posts) {
  const groups = new Map();
  for (const post of posts) {
    const key = post.own || post.same_page ? "own" : post.page || post.id;
    groups.set(key, [...(groups.get(key) || []), post]);
  }
  return [...groups.values()];
}

/** "• • • cnbc.com 4 posts", or "• video economy" for a source of one post. */
function sourceButton(posts, onclick) {
  const subs = subsOf(posts);
  const dots = subs.map(({ color }) => el("i", { style: `--c:${color}` }));
  const from = posts.length > 1 ? `${posts.length} posts` : posts[0].sub;
  const label = sourceLabel(posts[0]);
  const names = subs.map(({ sub }) => "r/" + sub).join(", ");
  return el("button", { class: "post-pill", title: `${posts[0].title} (${names})`, "aria-label": `${label}, ${names}`, onclick },
    el("span", { class: "src-dots" }, ...dots), label, el("span", { class: "pill-src" }, from));
}

/** In the split the card's headline sits in the other column, so the pane names the post. */
function paneHead(posts) {
  const post = posts[0];
  return el("div", { class: "src-from" }, chip(post, { color: storyColor(post.sub) }), el("span", { class: "src-post", title: post.title }, post.title), splitButton(...posts));
}

function failure(post, error) {
  const out = /^https?:/.test(post.link || "") ? el("a", { href: post.link, target: "_blank", rel: "noopener" }, `Open ${post.domain || "the site"} ↗`) : "";
  return el("p", { class: "notice" }, `Can't show it here: ${error.message}. `, out);
}

/** The picked post's title becomes the card's headline and the bar's title. */
function setHeadline(page, post) {
  const headline = page.talk.querySelector(".pp-title");
  if (headline) {
    headline.textContent = post.title;
    headline.classList.toggle("long", post.title.length > 90);
  }
  page.bar.querySelector(".title").textContent = post.title;
}
