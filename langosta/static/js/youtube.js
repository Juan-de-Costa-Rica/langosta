// YouTube links: the card before playing and the player. YouTube is not contacted until a click.

import { el, pictureStyle } from "./dom.js";
import { sign } from "./icons.js";

const VIDEO_LINK = /^https?:\/\/(?:(?:www|m|music)\.)?(?:youtube\.com\/(?:watch\?(?:[^#]*&)?v=|(shorts|live|embed)\/)|youtu\.be\/)([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])/;

/** {id, start (seconds), tall (a Short)} for a YouTube video link, else null. */
export function youtubeOf(link) {
  const match = (link || "").match(VIDEO_LINK);
  if (!match) return null;
  const given = (link.match(/[?&#](?:t|start)=([0-9hms]+)/) || [])[1] || "";
  // "1h2m3s" adds up its parts; a bare number is seconds.
  const [, hours, minutes, seconds] = given.match(/^(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s?)?$/) || [];
  const start = (Number(hours) || 0) * 3600 + (Number(minutes) || 0) * 60 + (Number(seconds) || 0);
  return { id: match[2], start, tall: match[1] === "shorts" };
}

export function youtubePlayer(video) {
  const start = video.start ? "&start=" + video.start : "";
  const src = `https://www.youtube-nocookie.com/embed/${video.id}?autoplay=1&rel=0&playsinline=1${start}`;
  // YouTube refuses an embed that sends no referrer.
  return el("div", { class: "yt-box" + (video.tall ? " tall" : "") },
    el("iframe", { src, title: "YouTube video", allow: "autoplay; encrypted-media; picture-in-picture; fullscreen",
      allowfullscreen: "allowfullscreen", referrerpolicy: "strict-origin-when-cross-origin" }));
}

/** The post's picture with Play and Open; playing puts the player in the card's place. */
export function youtubeCard(video, post) {
  const site = post.domain && !post.domain.startsWith("self.") ? post.domain : "youtube.com";
  const card = el("div", { class: "src-fail yt-card" });
  const play = () => card.replaceWith(youtubePlayer(video));
  card.append(
    el("button", { class: "th yt-th", title: "Play here", style: pictureStyle(post.thumb), onclick: play },
      el("span", { class: "yt-go" }, sign("play"))),
    el("span", { class: "sf-text" }, el("span", { class: "k" }, site), el("span", { class: "sf-why" }, "A video. It plays here when you click Play.")),
    el("span", { class: "sf-links" },
      el("button", { class: "tool yt-play", onclick: play }, sign("play"), "Play"),
      el("a", { class: "tool", href: post.link, target: "_blank", rel: "noopener" }, "Open ↗")));
  return card;
}
