// The switch for the count on the tab: it turns, keeps the choice on this device, and turns back.
import { appModule, report } from "./common.js";

const { tabCount } = await appModule("dom.js");
const button = () => document.querySelector('[aria-label="Unread in the tab"]');
const now = () => `${button().getAttribute("aria-checked")} ${tabCount.isOn()} ${document.activeElement === button()}`;
const said = [button().getAttribute("aria-checked")];
button().click();
said.push(now());
button().click();
said.push(now());
report(said.join(", ") === "false, true true true, false false true" ? "ok" : said.join(", "));
