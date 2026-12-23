// No part of a clip loads before Play. After it, the player asks for the stream, and falls back to the plain file.

import { report, until, videoAddresses, wait } from "./common.js";

const asked = (part) => performance.getEntriesByType("resource").some((entry) => entry.name.includes(part));

async function check() {
  const play = await until(() => document.querySelector(".clip-play"));
  if (!play) return "no Play button";
  await wait(500);
  const video = document.querySelector(".clip video");
  if (video.src || asked("/hls/") || asked("/vid/")) return "loaded before Play";
  const played = videoAddresses(".clip video");
  play.click();
  if (!await until(() => asked("/hls/landing/"))) return "the stream was not asked for";
  if (!video.controls) return "no controls after Play";
  // The made-up server has no stream, so the plain file must take over.
  return await until(() => played.some((src) => src.endsWith("/vid/landing/CMAF/720.mp4"))) ? "ok" : "no fallback: " + played;
}

check().then(report, (error) => report(String(error)));
