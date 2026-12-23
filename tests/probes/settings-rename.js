// Settings: a rename right after a number changed saves both, and until then no click works on the old page.
import { appModule, report, until, wait } from "./common.js";

const { data } = await appModule("dom.js");
await until(() => document.querySelector(".set-topic"));
const sent = [];
const renamed = () => sent.at(-1)?.topics?.[0].name === "Machines";
const send = window.fetch;
window.fetch = async (path, options) => {
  if (options?.method !== "POST") return send(path, options);
  sent.push(JSON.parse(options.body));
  if (renamed()) return new Promise(() => {});  // or the page would reload
  await wait(200);
  return Response.json({ places: data.places, sizes: data.sizes });
};
const topic = document.querySelector(".set-topic");
const places = data.places.slots[data.topics[0].key];
topic.querySelector(".topic-name").click();
topic.querySelector('.stepper [aria-label="More"]').click();
topic.querySelector('.stepper [aria-label="More"]').click();
topic.querySelector('[aria-label^="Rename"]').click();
const input = topic.querySelector(".topic-rename");
input.value = "Machines";
input.blur();
const locked = document.querySelector("main").inert;
await until(renamed);
const saved = sent.at(-1).topics?.[0];
report(!locked ? "the old page still takes clicks" : renamed() && saved.slots === places + 2 ? "ok" : `the last save has ${JSON.stringify(saved)}`.slice(0, 300));
