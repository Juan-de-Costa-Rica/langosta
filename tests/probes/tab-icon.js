// The tab shows the lobster; with the setting on, the count of unread posts, up to 99, and the lobster again when all is read.
import { appModule, report } from "./common.js";

const { setTabIcon, tabCount } = await appModule("dom.js");
const icon = () => decodeURIComponent(document.querySelector("link[rel=icon]").href);
const isLobster = () => icon().endsWith("/img/icon.svg");
const said = [];
const expect = (what, right) => { if (!right) said.push(`${what}: ${icon().slice(-40)}`); };

expect("off", isLobster());
tabCount.set(true);
dispatchEvent(new StorageEvent("storage", { key: "tab-count" }));
expect("on in another tab", />\d+<\/text>/.test(icon()));
setTabIcon(124);
expect("many", icon().includes(">99</text>"));
setTabIcon(0);
expect("all read", isLobster());
tabCount.set(false);
setTabIcon(7);
expect("off again", isLobster());
report(said.join("; ") || "ok");
