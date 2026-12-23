// A clip without a stream plays inside the list: the player starts once it is on the page.
import { report, until, videoAddresses } from "./common.js";

const played = videoAddresses(".expando .clip video");
const button = await until(() => document.querySelector('[data-id="video1"] .th'));
button?.click();
await until(() => played.length);
report(!button ? "no button to play it" : !played.length ? "no player" : played[0].endsWith("/packaged/moon/muxed-medium.mp4") ? "ok" : "it plays " + played[0]);
