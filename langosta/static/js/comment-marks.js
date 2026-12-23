// Marks on comments that are worth more than their score says: an answer, an expert, sources, a long read.

import { el } from "./dom.js";
import { plainText } from "./text.js";

const SOURCES = /href="https?:\/\/[^"]*(doi\.org|\.gov[/"]|\.edu[/"]|wikipedia\.org|arxiv\.org|ncbi\.nlm|pubmed|jstor\.org|nature\.com|sciencedirect|springer|nber\.org|ssrn\.com|who\.int)/i;
// Subs that check who somebody is before they give a flair. Elsewhere a flair may be a joke.
const EXPERT_SUBS = /^(science|askscience|askhistorians|askeconomics|askengineers|askculinary)$/i;
const LONG_WORDS = 250;

/** The mark of a comment in `sub`, or "" when it earns none. */
export function markOf(comment, sub) {
  // Reddit hides the scores of young comments; they pass every bar.
  const scores = (least) => !comment.score || comment.score === "•" || comment.score_n >= least;
  const text = plainText(comment.body);
  const words = text.split(" ").length;
  if (/^outoftheloop$/i.test(sub) && comment.depth === 0 && /^answer\s*:/i.test(text)) return mark("answer", "✓", "Answer");
  if (comment.flair && EXPERT_SUBS.test(sub) && scores(5)) return mark("expert", "◆", "Expert");
  if (SOURCES.test(comment.body) && scores(10)) return mark("sources", "§", "Has sources");
  if (words >= LONG_WORDS && scores(20)) return mark("long", "¶", `${Math.round(words / 230)} min read`);
  return "";
}

const mark = (kind, sign, label) => el("span", { class: `mark mark-${kind}` }, el("i", {}, sign), label);
