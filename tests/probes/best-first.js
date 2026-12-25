// A story's comments under "Top": the answer with the star is the first one.
import { report, until, wait } from "./common.js";

await until(() => document.querySelector(".mix-subs:not([hidden])"));
await wait(1500);
const first = document.querySelector(".cm-list > .cm.d0:not(.bot)");
report(first?.classList.contains("best") && first.textContent.includes("The best of all") ? "ok" : "the starred answer is not first");
