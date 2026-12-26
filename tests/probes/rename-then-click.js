// Settings: the click that ends a rename still counts, and the new name is saved.

import { report, until, wait } from "./common.js";

const topics = () => [...document.querySelectorAll(".set-topic")];

async function check() {
  await until(() => topics().length > 1);
  topics()[0].querySelector(".topic-name").click();
  topics()[0].querySelector('[aria-label^="Rename"]').click();
  const input = topics()[0].querySelector(".topic-rename");
  input.value = "Machines";
  const other = topics()[1].querySelector(".topic-name");
  const press = (type) => other.dispatchEvent(new MouseEvent(type, { bubbles: true, cancelable: true }));
  press("mousedown");
  input.blur();
  if (document.querySelector("main").inert) return "the page is locked before the click";
  press("mouseup");
  press("click");
  if (other.getAttribute("aria-expanded") !== "true") return "the click did nothing";
  await until(() => topics()[0].querySelector(".topic-name")?.textContent === "Machines");
  await wait(300);
  const { topics: saved } = await (await fetch("/settings.json")).json();
  return saved[0].name === "Machines" ? "ok" : `saved as ${saved[0].name}`;
}

check().then(report, (error) => report(String(error)));
