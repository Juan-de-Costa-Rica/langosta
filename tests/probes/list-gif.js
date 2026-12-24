// A GIF on the list has its own mark. A click plays its light video over and over, or the GIF itself if that does not work.
import { report, until, videoAddresses } from "./common.js";

async function check() {
  const played = videoAddresses(".expando .clip video");
  const button = await until(() => document.querySelector('[data-id="gif1"] .th'));
  if (button?.textContent !== "GIF" || button.getAttribute("aria-label") !== "Play the GIF here") return "no mark: " + button?.textContent;
  button.click();
  const video = await until(() => document.querySelector(".expando .clip video"));
  if (!video?.loop || !video.muted) return "it is no silent loop";
  if (!await until(() => played.length) || !played[0].includes("format=mp4")) return "it plays " + played[0];
  return await until(() => document.querySelector(".expando .gif.playing")) ? "ok" : "no GIF in place of the broken video";
}

check().then(report, (error) => report(String(error)));
