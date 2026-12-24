// "Fold replies" leaves a line with the count in place of the replies. A click on it opens those of one comment.

import { report, until } from "./common.js";

const answers = () => [...document.querySelectorAll(".cm.d0")].filter((answer) => answer.querySelector(".cm-kids"));
const lines = () => [...document.querySelectorAll(".kids-line")].filter((line) => line.offsetHeight).map((line) => line.textContent).join(", ");

async function check() {
  await until(() => answers().length);
  const button = [...document.querySelectorAll(".cm-tools .tool")].find((one) => one.textContent === "Fold replies");
  if (lines()) return `lines before a click: ${lines()}`;
  button.click();
  const folded = lines();
  if (folded.split(", ").length !== answers().length || !/^\d+ repl(y|ies)/.test(folded)) return `folded: ${folded}`;
  const [first] = answers();
  first.querySelector(".kids-line").click();
  if (!first.querySelector(".cm-kids").offsetHeight) return "a click on the line did not open its replies";
  button.click();
  if (first.querySelector(".cm-kids").offsetHeight) return "with one open, the button did not fold it again";
  button.click();
  return lines() ? `lines after opening all: ${lines()}` : "ok";
}

check().then(report, (error) => report(String(error)));
