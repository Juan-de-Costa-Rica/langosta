// A long thread comes in pieces. What a reader does before the last piece still reaches every comment, and nothing on the page moves.

import { report, until, wait } from "./common.js";

const answers = () => [...document.querySelectorAll(".cm.d0")];
const count = () => answers().length;
const button = (label) => [...document.querySelectorAll(".cm-tools .tool")].find((one) => one.textContent === label);
const says = (n) => answers().find((answer) => answer.querySelector(".cm-body").textContent === `bridge1 says number ${n}.`);
const topOf = (element) => Math.round(element.getBoundingClientRect().top);

async function check() {
  const problems = [];
  const expect = (isTrue, problem) => { if (!isTrue) problems.push(problem); };
  await until(() => count() === 60);
  const talk = document.querySelector(".talk");
  const press = (key, more) => talk.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, ...more }));

  /** Draw the comments anew; only the first piece is there at once. */
  const drawAnew = (sort = "Top") => {
    button(sort).click();
    expect(count() < 60, `${sort} drew all ${count()} at once`);
  };

  document.querySelector(".cm-tools").scrollIntoView({ behavior: "instant" });
  const tools = topOf(document.querySelector(".cm-tools"));
  drawAnew("In order");
  expect(topOf(document.querySelector(".cm-tools")) === tools, "sorting moved the page");
  await until(() => count() === 60);
  expect(topOf(document.querySelector(".cm-tools")) === tools, "the rest moved the page");
  expect(count() === 60, `only ${count()} came`);
  const inOrder = answers().map((answer) => answer.id).join();
  expect(inOrder.startsWith("c-bridge1c0,c-bridge1c1,") && inOrder.endsWith("c-bridge2c29"), "the order is wrong");

  drawAnew();
  press("f", { ctrlKey: true });
  expect(count() === 60, `the browser's search sees ${count()}`);
  drawAnew();
  dispatchEvent(new Event("beforeprint"));
  expect(count() === 60, `print sees ${count()}`);

  drawAnew();
  document.querySelector(".cm-tools").scrollIntoView({ behavior: "instant" });
  for (let i = 0; i < 40; i++) press("n");
  const jumped = answers().findIndex((answer) => answer.classList.contains("flash"));
  expect(jumped > 37, `40 times next went to answer ${jumped + 1}`);

  drawAnew();
  button("Fold replies").click();
  expect(answers().every((answer) => answer.classList.contains("kids-folded")) && count() === 60, "some replies did not fold");
  document.querySelector(".cm-tools").scrollIntoView({ behavior: "instant" });
  drawAnew("In order");
  expect(topOf(document.querySelector(".cm-tools")) === tools, "sorting folded comments moved the page");
  // On a first load nothing holds the list's height, so next has to draw a screen of comments from its answer on.
  // The simulated clock stalls a smooth scroll: this looks at the room for the jump, not at its end.
  drawAnew();
  document.querySelector(".cm-list").style.minHeight = "";
  const last = answers().at(-1);
  while (!last.classList.contains("flash")) press("n");
  const under = answers().at(-1).getBoundingClientRect().bottom - topOf(last);
  expect(under >= talk.clientHeight - 1, `next goes to an answer with ${Math.round(under)} px of comments from it on`);
  button("Fold replies").click();
  says(25).querySelector(".pill").click();

  drawAnew();
  const input = document.querySelector(".cm-tools input");
  const find = async (words) => { input.value = words; input.dispatchEvent(new Event("input")); await wait(300); };
  await find("bridge1 says number 29");
  expect(count() === 1 && says(29), `finding the last one shows ${count()}`);
  await find("");
  await until(() => count() === 60);
  expect(count() === 60, `after finding ${count()} came back`);
  expect(says(25).classList.contains("folded"), "sorting opened a folded comment");

  // Take a sub out and back in from the middle of the thread.
  const place = says(20);
  place.scrollIntoView({ block: "center", behavior: "instant" });
  const before = topOf(place);
  for (const total of [30, 60]) {
    document.querySelectorAll(".mix-subs .mix-sub")[1].click();
    await until(() => count() < total, 5);
    await until(() => count() === total);
    expect(count() === total, `the sub left ${count()} of ${total}`);
    // A mixed list draws names a little lower.
    expect(Math.abs(topOf(says(20)) - before) < 10, `the sub moved the page by ${topOf(says(20)) - before}`);
    expect(says(25).classList.contains("folded"), "the sub opened a folded comment");
  }
  return problems.join(", ") || "ok";
}

check().then(report, (error) => report(String(error)));
