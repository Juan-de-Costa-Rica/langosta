// The comments of a story's threads in one list, with a button per sub to add or take out.

import { ago, data, el, scrollerOf } from "./dom.js";
import { commentSection, totalOf } from "./comments.js";
import { storyColor, storyThread } from "./story.js";

export function storyComments(thread) {
  const here = { id: data.post.id, sub: data.post.sub, total: totalOf(thread), comments: thread.comments };
  const threads = [here, ...data.story.map((post) => ({ id: post.id, sub: post.sub, total: post.comments_n }))];
  const subs = groupBySub(threads, here);
  const load = (one) => (one === here ? Promise.resolve(here) : storyThread(one.id));
  const on = new Set([subs[0].sub]);
  const list = el("div", { class: "story-slot" });
  let turn = 0;

  async function draw() {
    const mine = ++turn;
    const wanted = subs.filter((group) => on.has(group.sub)).flatMap((group) => group.threads);
    // The old answers stay, dimmed: emptying the list would make the page jump.
    list.classList.add("loading");
    const results = await Promise.allSettled(wanted.map(load));
    if (mine !== turn) return;
    list.classList.remove("loading");
    const before = row.getBoundingClientRect().top;
    list.replaceChildren(...listParts(wanted, results, here));
    // Keep the row of subs where it was on screen.
    const moved = row.getBoundingClientRect().top - before;
    if (moved) scrollerOf(row).scrollBy(0, moved);
  }

  function choose(change) {
    change();
    paint();
    draw();
  }
  const buttons = subs.map(({ sub, total }) => el("button", { class: "mix-sub", title: "Add or take out this sub's answers",
    "aria-label": `r/${sub}, ${total.toLocaleString()} comments`,
    onclick: () => choose(() => (on.has(sub) ? on.delete(sub) : on.add(sub))) }, sub));
  // One bar, each sub as wide as its share. "only" covers the count on hover, so nothing moves.
  const chips = subs.map(({ sub, total }, i) => el("span", { class: "mix-chip", style: `--c:${storyColor(sub)};--n:${Math.max(1, total)}` }, buttons[i],
    el("span", { class: "mix-end" }, el("span", { class: "mix-n" }, total.toLocaleString()),
      el("button", { class: "mix-only", title: `Only r/${sub}'s answers`, onclick: () => choose(() => { on.clear(); on.add(sub); }) }, "only"))));
  const addAll = () => subs.forEach((group) => on.add(group.sub));
  const allButton = subs.length > 2 ? el("button", { class: "mix-all", title: "Every sub's answers in one list", onclick: () => choose(addAll) }, "All") : "";
  const paint = () => {
    row.classList.toggle("all-on", on.size === subs.length);
    subs.forEach(({ sub }, i) => {
      chips[i].classList.toggle("off", !on.has(sub));
      buttons[i].setAttribute("aria-pressed", on.has(sub));
    });
  };
  const row = el("div", { class: "mix-subs", role: "group", "aria-label": "Comments from" }, ...chips, allButton);
  paint();
  row.classList.add("all-on"); // the others come by themselves, so no "All" yet
  draw();
  // This thread shows at once; the others mix in once loaded.
  Promise.allSettled(threads.filter((one) => one !== here).map(load)).then(() => choose(addAll));
  return el("section", { class: "story-cms" }, row, list);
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
function listParts(wanted, results, here) {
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
    saved ? el("div", { class: "saved-note" }, `Reddit is blocking right now. Some comments are as saved ${ago(saved.value.saved_at)}.`) : "",
    failed.length && !comments.length ? "" : comments.length ? commentSection({ post: { comments_total: total }, comments }, { mixed })
      : el("p", { class: "muted" }, wanted.length ? "No comments yet." : "No sub is on. Click one above."),
  ];
}
