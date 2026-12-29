// The list, open in a tab of its own, follows a change on Settings. The count follows a skip at once, read posts do what was chosen,
// a skip can be undone, and the end of the list brings more.
import { appModule, report, until } from "./common.js";

const { data } = await appModule("dom.js");
await until(() => document.querySelector(".left-said"));
const said = [];
const same = (what, got, want) => { if (got !== want) said.push(`${what}: ${got}, not ${want}`); };
const left = () => document.querySelector(".left-said").textContent;
const unread = data.posts.filter((post) => !post.how).length;
const rows = () => document.querySelectorAll(".row[data-id]").length;
same("at first", left(), `${unread} to read`);

const send = window.fetch;
const first = document.querySelector(".row[data-id]").dataset.id;
window.fetch = async () => { throw new TypeError("offline"); };
document.querySelector(".row .skip").click();
await until(() => !document.querySelector(".leaving"));
same("a skip that fails", `${left()}, ${rows()} rows`, `${unread} to read, ${data.posts.length} rows`);
window.fetch = send;
document.querySelector(".row .skip").click();
await until(() => document.querySelector(".skipped-line"));
same("after a skip", left(), `${unread - 1} to read`);
same("buttons after one skip", [...document.querySelectorAll(".skipped-line .tool")].map((one) => one.textContent).join(), "Undo");
document.querySelector(".skipped-line .tool").click();
await until(() => !document.querySelector(".skipped-line"));
same("after Undo", `${left()}, first ${document.querySelector(".row[data-id]").dataset.id}`, `${unread} to read, first ${first}`);
document.querySelector(".row .skip").click();
await until(() => document.querySelector(".skipped-line"));
same("no end yet", document.querySelectorAll(".finished").length, 0);

const all = data.posts.length;
/** The list as the server would send it with another choice on Settings. */
async function choose(read_style) {
  window.fetch = async () => Response.json({ ...data, read_style });
  dispatchEvent(new StorageEvent("storage", { key: "settings-changed" }));
  await until(() => data.read_style === read_style);
  window.fetch = send;
}
const count = (selector) => document.querySelectorAll(selector).length;
await choose("sink");
const fold = () => document.querySelector(".list-end ~ details.sunk");
same("sink", `${rows()} rows, ${count(".sunk .row.thin")} in the fold, open ${fold()?.open}`, `${all} rows, ${all - unread + 1} in the fold, open false`);
fold().open = true;
const drawn = fold();
window.fetch = async () => Response.json({ ...data });
dispatchEvent(new StorageEvent("storage", { key: "post-opened" }));
same("the fold after news", await until(() => fold() !== drawn && fold().open), true);
window.fetch = send;
await choose("gray");
same("gray", `${rows()} rows, ${count(".row.gray")} gray`, `${all} rows, ${all - unread + 1} gray`);
await choose("same");
same("left alone", `${rows()} rows, ${count(".row.gray")} gray, ${count(".row.thin")} thin for the skip`, `${all} rows, 0 gray, 1 thin for the skip`);
await choose("thin");
same("thin", `${rows()} rows, ${count(".row.thin")} thin`, `${all} rows, ${all - unread + 1} thin`);
document.querySelector(".thin-undo").click();
same("Undo on a thin line", await until(() => left() === `${unread} to read`), true);
document.querySelector(".row .skip").click();
await until(() => document.querySelector(".skipped-line"));
await choose("gray");
await choose("thin");
same("the first row", document.querySelector(".row[data-id]").dataset.id, first);

const before = document.querySelectorAll(".row[data-id]").length;
const gone = data.posts.at(-1);
const posts = data.posts.filter((post) => post !== gone).map((post) => ({ ...post, how: post.how || "open" }));
window.fetch = async () => Response.json({ ...data, posts });
dispatchEvent(new StorageEvent("storage", { key: "settings-changed" }));
await until(() => !document.querySelector(`.row[data-id="${gone.id}"]`));
same("rows after a change on Settings", rows(), before - 1);
window.fetch = async () => Response.json({ ...data, posts: data.posts, top_ids: ["a-new-top"] });
dispatchEvent(new StorageEvent("storage", { key: "settings-changed" }));
same("the top follows the server", await until(() => data.top_ids.includes("a-new-top")), true);
same("with nothing left", left(), "All read");
await choose("sink");
same("the words when all is read", document.querySelector(".finished h2")?.textContent, "You’ve reached the end of Reddit.");
await choose("thin");
same("all of them thin", document.querySelectorAll(".row.thin").length, posts.length);
same("the end", document.querySelectorAll(".list-end .finished").length, 1);
window.fetch = send;
document.querySelector(".bring-more").click();
same("three more", await until(() => document.querySelectorAll(".topic.extra .row").length === 3), true);
same("the end again", document.querySelectorAll(".finished").length, 0);
report(said.join("; ") || "ok");
