// A clip without a stream plays inside the list: the player starts once it is on the page.
import { report, until } from "./common.js";

const button = await until(() => document.querySelector('[data-id="video1"] .th'));
button?.click();
const video = await until(() => document.querySelector(".expando .clip video"));
const started = video && await until(() => video.src.endsWith("/packaged/moon/muxed-medium.mp4"), 10);
report(!button ? "no button to play it" : !video ? "no player" : started ? "ok" : "the player has no video");
