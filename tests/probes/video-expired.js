// A page left open holds a video address that ended. Play asks for a new one, and says so when that fails too.
import { appModule, report, until } from "./common.js";

const { data } = await appModule("dom.js");
const asked = (part) => performance.getEntriesByType("resource").some((entry) => entry.name.includes(part));
const play = await until(() => document.querySelector(".clip-play"));
Object.assign(data.post, { hls: "", video: "/packaged/expired/clip.mp4?e=1" });
play.click();
const renewed = await until(() => asked("/comments.json") && asked("/hls/landing/"));
// The made-up video holds no picture, so the new address fails as well.
const said = await until(() => document.querySelector(".clip-fail a"));
report(!renewed ? "no new address was asked for" : !said ? "nothing says that the video failed" : "ok");
