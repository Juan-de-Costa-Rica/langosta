// The first list shows up on the waiting page by itself, without a reload.
import { appModule, report, until } from "./common.js";

const { data } = await appModule("dom.js");
window.still = true;
window.fetch = async () => Response.json({ ...data, loading: false, no_subs: true });
const waited = document.body.textContent.includes("Getting your first posts");
await until(() => document.body.textContent.includes("None of your subs is on"), 80);
const drawn = document.body.textContent.includes("None of your subs is on") && document.querySelectorAll("main").length === 1;
report(waited && drawn && window.still ? "ok" : `waited ${waited}, drawn ${drawn}`);
