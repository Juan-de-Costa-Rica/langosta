// Videos that only play in their site's own player: YouTube and Twitch clips. The site is not contacted until a click.

import { el, pictureStyle } from "./dom.js";
import { sign } from "./icons.js";

const YOUTUBE = /^https?:\/\/(?:(?:www|m|music)\.)?(?:youtube\.com\/(?:watch\?(?:[^#]*&)?v=|(shorts|live|embed)\/)|youtu\.be\/)([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])/;
const TWITCH_CLIP = /^https?:\/\/(?:(?:www|m)\.)?(?:twitch\.tv\/\w+\/clip|clips\.twitch\.tv)\/(?!embed\b)([\w-]+)/;

// Links to a video that the server finds the file of. The list only knows the link.
const VIDEO_FILE = /^https?:\/\/(?:(?:www\.)?streamable\.com\/\w|(?:i\.)?imgur\.com\/\w+\.(?:gifv|mp4|webm)\b)/;

export const leadsToFile = (link) => VIDEO_FILE.test(link || "");

/** {name, src, tall} for a link that an outside player shows; `refused` says why it cannot here. Null for any other link. */
export function outsidePlayer(link, place = location) {
  return youtube(link || "") || twitchClip(link || "", place);
}

function youtube(link) {
  const match = link.match(YOUTUBE);
  if (!match) return null;
  const given = (link.match(/[?&#](?:t|start)=([0-9hms]+)/) || [])[1] || "";
  // "1h2m3s" adds up its parts; a bare number is seconds.
  const [, hours, minutes, seconds] = given.match(/^(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s?)?$/) || [];
  const start = (Number(hours) || 0) * 3600 + (Number(minutes) || 0) * 60 + (Number(seconds) || 0);
  const src = `https://www.youtube-nocookie.com/embed/${match[2]}?autoplay=1&rel=0&playsinline=1${start ? "&start=" + start : ""}`;
  return { name: "YouTube", src, tall: match[1] === "shorts" };
}

function twitchClip(link, place) {
  const match = link.match(TWITCH_CLIP);
  if (!match) return null;
  // Twitch shows its player only inside a page with a name on https, or on localhost.
  const isNamed = !/^[\d.]+$|:/.test(place.hostname);
  if (place.hostname !== "localhost" && !(place.protocol === "https:" && isNamed)) return { name: "Twitch", refused: "Twitch clips play here only when Langosta has an https address." };
  return { name: "Twitch", src: `https://clips.twitch.tv/embed?clip=${match[1]}&parent=${place.hostname}&autoplay=true` };
}

export function outsideFrame(player) {
  // YouTube refuses an embed that sends no referrer.
  return el("div", { class: "embed-box" + (player.tall ? " tall" : "") },
    el("iframe", { src: player.src, title: `${player.name} video`, allow: "autoplay; encrypted-media; picture-in-picture; fullscreen",
      allowfullscreen: "allowfullscreen", referrerpolicy: "strict-origin-when-cross-origin" }));
}

/** The post's picture with Play and Open; playing puts the player in the card's place. */
export function outsideCard(player, post) {
  const site = post.domain && !post.domain.startsWith("self.") ? post.domain : player.name;
  const card = el("div", { class: player.refused ? "src-fail" : "src-fail embed-card" });
  const play = () => card.replaceWith(outsideFrame(player));
  card.append(
    player.refused ? el("span", { class: "th", style: pictureStyle(post.thumb) })
      : el("button", { class: "th embed-th", title: "Play here", style: pictureStyle(post.thumb), onclick: play }, el("span", { class: "embed-go" }, sign("play"))),
    el("span", { class: "sf-text" }, el("span", { class: "k" }, site), el("span", { class: "sf-why" }, player.refused || "A video. It plays here when you click Play.")),
    el("span", { class: "sf-links" },
      player.refused ? "" : el("button", { class: "tool embed-play", onclick: play }, sign("play"), "Play"),
      el("a", { class: "tool", href: post.link, target: "_blank", rel: "noopener" }, "Open ↗")));
  return card;
}
