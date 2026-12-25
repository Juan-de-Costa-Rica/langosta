// The comments of a story's threads in one list, with a button per sub to add or take out.

import { ago, data, el, scrollerOf } from "./dom.js";
import { commentSection, drawTo, newView, totalOf } from "./comments.js";
import { storyColor, storyThread } from "./story.js";

export function storyComments(thread) {
  const here = { id: data.post.id, sub: data.post.sub, total: totalOf(thread), comments: thread.comments };
  const load = (one) => (one === here ? Promise.resolve(here) : storyThread(one.id));
  const row = el("div", { class: "mix-subs", role: "group", "aria-label": "Comments from" });
  const list = el("div", { class: "story-slot" });
  const on = new Set([here.sub]);
  const view = newView();
  let subs = [];
  let paint = () => {};
  let turn = 0;

  async function draw() {
    const mine = ++turn;
    const wanted = subs.filter((group) => on.has(group.sub)).flatMap((group) => group.threads);
    // The old answers stay, dimmed: emptying the list would make the page jump.
    list.classList.add("loading");
    const results = await Promise.allSettled(wanted.map(load));
    if (mine !== turn) return;
    list.classList.remove("loading");
    const scroller = scrollerOf(row);
    const anchor = readingPlace(row, list);
    const before = anchor.getBoundingClientRect().top;
    const typing = list.contains(document.activeElement) && document.activeElement.matches("input") ? document.activeElement : null;
    const caret = typing && [typing.selectionStart, typing.selectionEnd];
    list.replaceChildren(...listParts(wanted, results, here, view));
    if (typing) {
      const input = list.querySelector("input");
      input?.focus({ preventScroll: true });
      input?.setSelectionRange(...caret);
    }
    // What the reader looks at stays where it was on screen.
    const place = () => (anchor === row ? row : document.getElementById(anchor.id));
    if (list.querySelector(".cm-list")) drawTo(place, scroller, before);
    const now = place();
    const moved = now ? now.getBoundingClientRect().top - before : 0;
    if (moved) scroller.scrollBy({ top: moved, behavior: "instant" });
  }

  let hasChosen = false;
  function choose(change) {
    hasChosen = true;
    change();
    paint();
    draw();
  }
  const addAll = () => subs.forEach((group) => on.add(group.sub));

  /** One bar for the subs of the story as it is now, each piece as long as the sub's share, over their names. */
  function fillRow() {
    subs = groupBySub([here, ...data.story.map((post) => ({ id: post.id, sub: post.sub, total: post.comments_n }))], here);
    row.hidden = subs.length < 2;
    const buttons = subs.map(({ sub, total }) => el("button", { class: "mix-sub", title: "Add or take out this sub's answers",
      "aria-label": `r/${sub}, ${total.toLocaleString()} comments`,
      onclick: () => choose(() => (on.has(sub) ? on.delete(sub) : on.add(sub))) }, sub));
    // "only" covers the count on hover, so nothing moves.
    const chips = subs.map(({ sub, total }, i) => el("span", { class: "mix-chip", style: `--c:${storyColor(sub)};` }, buttons[i],
      el("span", { class: "mix-end" }, el("span", { class: "mix-n" }, total.toLocaleString()),
        el("button", { class: "mix-only", title: `Only r/${sub}'s answers`, onclick: () => choose(() => { on.clear(); on.add(sub); }) }, "only"))));
    const allButton = subs.length > 2 ? el("button", { class: "mix-all", title: "Every sub's answers in one list", onclick: () => choose(addAll) }, "Show all") : "";
    const pieces = subs.map(({ sub, total }) => el("i", { style: `--c:${storyColor(sub)};flex-grow:${Math.max(1, total)}` }));
    row.replaceChildren(el("span", { class: "mix-bar", "aria-hidden": "true" }, ...pieces), ...chips, allButton);
    paint = () => {
      row.classList.toggle("all-on", on.size === subs.length);
      subs.forEach(({ sub }, i) => {
        for (const part of [chips[i], pieces[i]]) part.classList.toggle("off", !on.has(sub));
        buttons[i].setAttribute("aria-pressed", on.has(sub));
      });
    };
    paint();
  }

  fillRow();
  row.classList.add("all-on"); // the others come by themselves, so no "All" yet
  draw();
  // This thread shows at once; the others mix in once loaded, unless the reader has picked by then.
  Promise.allSettled(data.story.map(load)).then(() => { if (!hasChosen) choose(addAll); });
  document.addEventListener("storychanged", () => {
    fillRow();
    [...on].filter((sub) => !subs.some((group) => group.sub === sub)).forEach((sub) => on.delete(sub));
    if (!on.size) addAll();
    paint();
    draw();
  });
  return el("section", { class: "story-cms" }, row, list);
}

/** The comment in the middle of the screen once the row of subs is out of sight, else the row. */
function readingPlace(row, list) {
  const { top, height } = scrollerOf(row).getBoundingClientRect();
  if (row.getBoundingClientRect().bottom > top) return row;
  const isAbove = (comment) => comment.offsetHeight && comment.getBoundingClientRect().top <= top + height / 2;
  return [...list.querySelectorAll(".cm[id]")].findLast(isAbove) || row;
}

/** [{sub, threads, total}]: this post's sub first, then the busiest. */
function groupBySub(threads, here) {
  const groups = new Map();
  for (const thread of threads) {
    const name = thread.sub.toLowerCase();
    if (!groups.has(name)) groups.set(name, { sub: thread.sub, threads: [], total: 0 });
    groups.get(name).threads.push(thread);
    groups.get(name).total += Number(thread.total || 0);
  }
  const own = groups.get(here.sub.toLowerCase());
  return [own, ...[...groups.values()].filter((group) => group !== own).sort((a, b) => b.total - a.total)];
}

/** The notices and the comment section for the threads just loaded. */
function listParts(wanted, results, here, view) {
  const mixed = wanted.length > 1;
  const comments = [];
  let total = 0;
  results.forEach((result, si) => {
    if (result.status !== "fulfilled") return;
    const sub = wanted[si].sub;
    total += Number(result.value.total || 0);
    const rank = new Map(result.value.comments.filter((c) => c.depth === 0).sort((a, b) => b.score_n - a.score_n).map((c, i) => [c.id, i]));
    let mix = 0;
    for (const comment of result.value.comments) {
      if (comment.depth === 0) mix = rank.get(comment.id);
      comments.push(mixed ? { ...comment, sub, subColor: storyColor(sub), mix, si } : comment);
    }
  });
  const failed = wanted.filter((_, i) => results[i].status === "rejected").map((one) => "r/" + one.sub);
  const saved = results.find((r) => r.status === "fulfilled" && r.value.saved_at && r.value !== here);
  return [
    failed.length ? el("p", { class: "notice" }, `Could not load ${failed.join(", ")}. Click the sub again to retry.`) : "",
    saved ? el("div", { class: "saved-note" }, `Some of these comments are copies saved ${ago(saved.value.saved_at)}, because Reddit did not send them just now.`) : "",
    failed.length && !comments.length ? "" : comments.length ? commentSection({ post: { comments_total: total }, comments }, { mixed, view, color: storyColor((wanted[0] || here).sub) })
      : el("p", { class: "muted" }, wanted.length ? "No comments yet." : "No sub is on. Click one above."),
  ];
}
