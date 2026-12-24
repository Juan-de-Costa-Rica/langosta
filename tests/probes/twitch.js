// A Twitch clip: Twitch refuses an address like 127.0.0.1, so the card only offers the link. With a name on https it plays.

import { appModule, report, until } from "./common.js";

const CLIP = "https://www.twitch.tv/some_one/clip/SoftSamosa-cSsP_nY0";

async function check() {
  const { outsidePlayer } = await appModule("outside-players.js");
  const card = await until(() => document.querySelector(".src-fail"));
  if (!card) return "no card: " + (document.querySelector(".src-fail")?.textContent || "none").slice(0, 80);
  if (card.querySelector("button") || !card.textContent.includes("https address")) return "offers to play: " + card.textContent;
  const { src } = outsidePlayer(CLIP, { protocol: "https:", hostname: "paper.example.ts.net" });
  if (src !== "https://clips.twitch.tv/embed?clip=SoftSamosa-cSsP_nY0&parent=paper.example.ts.net&autoplay=true") return "player " + src;
  if (!outsidePlayer(CLIP, { protocol: "http:", hostname: "localhost" }).src) return "refused on localhost";
  if (!outsidePlayer(CLIP, { protocol: "https:", hostname: "192.168.1.20" }).refused) return "plays on a bare address";
  return outsidePlayer("https://www.twitch.tv/some_one", location) ? "a channel is no clip" : "ok";
}

check().then(report, (error) => report(String(error)));
