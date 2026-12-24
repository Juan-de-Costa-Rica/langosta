// The keyboard scrolls a post from the start, and "Next answer" goes on from where the reader scrolled to.

import { report, until, wait } from "./common.js";

async function check() {
  await until(() => document.querySelectorAll(".cm.d0").length > 7);
  const talk = document.querySelector(".talk");
  if (document.activeElement !== talk) return "the comments do not have the focus";
  const answers = [...document.querySelectorAll(".cm.d0")];
  const jumped = () => answers.findIndex((answer) => answer.classList.contains("flash"));
  const press = async (key) => { talk.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true })); await wait(100); };
  document.querySelector(".fab").click();
  if (jumped() !== 0) return `the first press went to ${jumped()}`;
  answers[4].scrollIntoView({ block: "start", behavior: "instant" });
  talk.dispatchEvent(new WheelEvent("wheel", { bubbles: true }));
  await press("n");
  if (jumped() !== 5) return `from the fifth answer it went to ${jumped() + 1}`;
  await press("n");
  if (jumped() !== 6) return `a second press went to ${jumped() + 1}`;
  await press("p");
  return jumped() === 5 ? "ok" : `the way back went to ${jumped() + 1}`;
}

check().then(report, (error) => report(String(error)));
