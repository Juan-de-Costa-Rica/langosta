// How the post page is laid out: the source beside the comments, or stacked on top of them.
// A narrow screen has one column, where the source opens from its card.

import { closeOnBack } from "./back-closes.js";
import { data, el } from "./dom.js";
import { sideIcon, stackIcon } from "./icons.js";
import { drawMini } from "./listen.js";
import { local } from "./storage.js";
import { pausePlayers } from "./video.js";

const MIN = 0.2;
const MAX = 0.8;
const WIDTHS = [0.32, 0.5, 0.68];  // the steps of the [ and ] keys
const clamp = (ratio) => Math.min(MAX, Math.max(MIN, ratio));

// The split is one number, the share of the width the source takes. `state.hasSource` is
// whether this post's own source is (still) there; a story's other posts are sources too.
export function createSplit(page) {
  const post = data.post;
  const knownBad = post.kind === "article" && Boolean(data.article_state) && data.article_state !== "ok";
  const hasSource = (post.kind === "article" && !knownBad) || post.kind === "image";
  const sourceName = post.kind === "article" ? "Article" : "Picture";
  const narrow = window.matchMedia("(max-width: 900px)");
  const wantsStack = () => !narrow.matches && local.getItem("layout") === "stack";
  const state = {
    ratio: clamp(Number(local.getItem("split")) || 0.5),
    stacked: wantsStack(),
    open: hasSource && !narrow.matches && !wantsStack(),
    hasSource,
  };

  const divider = el("div", { class: "divider", title: "Drag to resize · double-click for even" }, el("span", { class: "grip" }));
  const element = el("main", { class: "flow" }, page.source, page.talk, divider);
  const buttons = el("div", { class: "seg modes" });
  const split = {
    state, element, buttons, sourceName, knownBad, apply, setOpen,
    /** The source switch sets these: redraw its buttons, and show another post's source when there is one. */
    onApply: () => {},
    pickSource: null,
    hasAnySource: () => state.hasSource || split.pickSource !== null,
  };

  /** A page with no source of its own never opens an empty pane. */
  function needSource() {
    if (!state.hasSource && split.pickSource) split.pickSource();
  }
  const save = () => local.setItem("split", state.ratio.toFixed(3));
  function setStacked(value) {
    state.stacked = value;
    local.setItem("layout", value ? "stack" : "split");
  }
  let isClosed = null;  // set while the source covers the comments of a narrow screen
  function setOpen(value) {
    state.open = value;
    const covers = value && narrow.matches;
    if (covers) isClosed ||= closeOnBack(() => setOpen(false));
    else if (isClosed) {
      isClosed();
      isClosed = null;
    }
    apply();
  }

  /** `animate` is false while dragging, so the panes follow the hand. */
  function apply(animate = true) {
    const { open, ratio } = state;
    page.source.inert = !open;  // out of sight, so out of the keyboard's way too
    document.body.classList.toggle("dragging", !animate);
    document.body.classList.toggle("m-col", !open);
    document.body.classList.toggle("m-split", open);
    document.body.classList.toggle("m-stack", !open && state.stacked && split.hasAnySource());
    element.style.gridTemplateColumns = open && !narrow.matches ? `${ratio}fr ${1 - ratio}fr` : "0fr 1fr";
    divider.style.left = `calc(${(ratio * 100).toFixed(2)}% - 6px)`;
    buttons.style.display = split.hasAnySource() && !narrow.matches ? "" : "none";
    buttons.replaceChildren(
      layoutButton("Side by side", "drag the divider, or press [ and ], to set the widths", false, sideIcon()),
      layoutButton("Stacked", `${sourceName.toLowerCase()} on top, comments below`, true, stackIcon()));
    // The pane and the stacked copy each have their own players; one of the two is out of sight now.
    if (animate) (open ? page.talk.querySelectorAll(".inline-src") : [page.source]).forEach((hidden) => pausePlayers(hidden));
    split.onApply();
    drawMini();  // the article's own Listen bar came or went
  }

  function layoutButton(label, help, stacked, icon) {
    const on = stacked ? state.stacked && !state.open : state.open;
    return el("button", { class: "tool pic" + (on ? " on" : ""), title: `${label}: ${help} (key s switches)`, "aria-label": label, "aria-pressed": String(on),
      onclick: () => choose(stacked) }, icon);
  }

  function choose(stacked) {
    setStacked(stacked);
    state.open = !stacked;
    needSource();
    apply();
  }

  divider.addEventListener("pointerdown", (e) => {
    divider.setPointerCapture(e.pointerId);
    const move = (event) => {
      const rect = element.getBoundingClientRect();
      state.ratio = clamp((event.clientX - rect.left) / rect.width);
      apply(false);
    };
    const up = () => {
      divider.removeEventListener("pointermove", move);
      divider.removeEventListener("pointerup", up);
      save();
      apply();
    };
    divider.addEventListener("pointermove", move);
    divider.addEventListener("pointerup", up);
  });
  divider.addEventListener("dblclick", () => { state.ratio = 0.5; save(); apply(); });

  /** [ gives the source more room, ] the comments: one step. */
  function step(wider) {
    if (!state.open) return choose(false);
    const next = wider ? WIDTHS.find((width) => width > state.ratio + 0.04) : WIDTHS.findLast((width) => width < state.ratio - 0.04);
    if (!next) return;
    state.ratio = next;
    save();
    apply();
  }

  narrow.addEventListener("change", () => {
    state.stacked = wantsStack();
    setOpen(state.hasSource && !narrow.matches && !state.stacked);
  });

  document.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.target.tagName === "INPUT" || document.querySelector(".lb") || !split.hasAnySource()) return;
    if (narrow.matches) {
      if (e.key === "Escape") setOpen(false);
      return;
    }
    if (e.key === "[" || e.key === "]") step(e.key === "[");
    if (e.key === "s") choose(!state.stacked);
  });
  return split;
}
