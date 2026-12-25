// The end of a read list asks for a coffee on a Sunday, and on no other day.
import { report, until } from "./common.js";

const { today } = JSON.parse(document.getElementById("data").textContent);
const end = await until(() => document.querySelector(".finished"));
const link = end?.querySelector(".fin-ask a");
const isSunday = today === "2026-12-27";
report(!end ? "no end of the list" : Boolean(link) !== isSunday ? `${today}: ${link ? "it asks" : "it does not ask"}` : link && link.href !== "https://langosta.online/#coffee" ? link.href : "ok");
