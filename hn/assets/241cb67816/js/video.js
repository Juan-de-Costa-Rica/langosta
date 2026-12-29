// Videos. No part of one is fetched before Play, only its still picture.
// Reddit's own clips play from their HLS stream: small pieces, with sound, in a size that fits the player.

import { el } from "./dom.js";
import { gifPicture } from "./gif.js";
import { sign } from "./icons.js";

const STREAM_OPTIONS = {
  capLevelToPlayerSize: true,
  maxBufferLength: 20, // seconds ahead
  maxMaxBufferLength: 40,
  backBufferLength: 20,
  enableWorker: false, // the security policy allows no blob scripts, and these streams need no conversion
};

/** A player for `post` ({video, gif, hls, poster, width, height, link}), which is Reddit's post `id`. `play: true` starts it at once. */
export function videoPlayer(post, id, { className = "", play = false } = {}) {
  let renewed = false;
  const video = el("video", { class: className, playsinline: "", preload: "none", poster: post.poster || null });
  if (post.width && post.height) video.style.aspectRatio = `${post.width} / ${post.height}`;
  if (post.gif) video.loop = video.muted = true;
  const button = el("button", { class: "clip-play", type: "button", "aria-label": post.gif ? "Play the GIF" : "Play", onclick: start },
    el("i", { class: post.gif ? "word" : null }, post.gif ? "GIF" : sign("play")));
  const box = el("div", { class: "clip" }, video, button);

  async function start() {
    button.remove();
    video.controls = true;
    video.addEventListener("play", () => pauseOthers(video));
    video.addEventListener("error", recover);
    await load(post);
  }

  async function load(source, from = 0) {
    if (from) video.addEventListener("loadedmetadata", () => { video.currentTime = from; }, { once: true });
    if (source.hls) await openStream(video, source);
    else video.src = source.video;
    if (!video.isConnected) return closePlayer(video); // closed while the player loaded
    // Another source may have taken its place meanwhile. A browser may also want one more click; the controls are there for it.
    if (video.getClientRects().length) video.play().catch(() => {});
  }

  // Reddit's video addresses stop working after some hours, and the page may have been open longer.
  async function recover() {
    if (!video.isConnected) return;
    if (post.gif && post.image) return box.replaceWith(gifPicture(post.image, { className, play: true }));
    if (!renewed) {
      renewed = true;
      const from = video.currentTime;
      // Not media.json: asking for that counts as reading the post.
      const { post: fresh } = await fetch(`/hn/posts/${id}/comments.json`).then((answer) => answer.json()).catch(() => ({}));
      if (fresh?.video && fresh.video !== post.video) return load(fresh, from);
    }
    closePlayer(video);
    box.replaceChildren(failure(post, id, () => box.replaceWith(videoPlayer(post, id, { className, play: true }))));
  }

  if (play) queueMicrotask(start); // the caller puts the player on the page first
  else if (post.hls) whenIdle(loadHls); // so that Play finds the player ready
  return box;
}

function failure(post, id, retry) {
  const outside = /^https?:/.test(post.link || "") ? post.link : "";
  const link = el("a", { href: outside || `https://www.reddit.com/comments/${id}`, target: "_blank", rel: "noopener noreferrer" },
    `Watch it on ${outside ? new URL(outside).hostname.replace(/^www\./, "") : "Reddit"} ↗`);
  return el("p", { class: "clip-fail muted", role: "status" }, "This video did not load. ",
    el("button", { class: "tool", onclick: retry }, "Try again"), " ", link);
}

/** Pause what plays inside `box`, before it goes out of sight. */
export function pausePlayers(box = document) {
  box.querySelectorAll("video").forEach((video) => video.pause());
  box.querySelectorAll(".reads-here .read-here").forEach((button) => button.click()); // a site's own page may play too
  // An outside frame takes no orders. A new one without autoplay waits for a click, and adds no step to the history.
  box.querySelectorAll(".embed-box iframe").forEach((frame) => {
    const fresh = frame.cloneNode();
    fresh.src = frame.src.replace("autoplay=1", "autoplay=0").replace("autoplay=true", "autoplay=false");
    frame.replaceWith(fresh);
  });
}

/** Stop every player inside `box` and let go of what they buffered. */
export function closePlayers(box) {
  box.querySelectorAll("video").forEach(closePlayer);
}

function closePlayer(video) {
  video.pause();
  streams.get(video)?.destroy();
  video.removeAttribute("src");
}

const streams = new WeakMap(); // video: its hls.js stream

async function openStream(video, post) {
  const Hls = await loadHls().catch(() => null);
  if (!Hls?.isSupported()) {
    video.src = video.canPlayType("application/vnd.apple.mpegurl") ? post.hls : post.video;
    return;
  }
  const stream = new Hls(STREAM_OPTIONS);
  streams.set(video, stream);
  stream.once(Hls.Events.BUFFER_CREATED, (_, { tracks }) => {
    if (!tracks.audio && !tracks.audiovideo) video.after(el("span", { class: "no-sound", role: "status" }, "No sound"));
  });
  stream.on(Hls.Events.ERROR, (_, error) => {
    if (!error.fatal) return;
    stream.destroy();
    video.src = post.video; // the picture alone is better than nothing
    video.play().catch(() => {});
  });
  stream.loadSource(post.hls);
  stream.attachMedia(video);
}

const whenIdle = window.requestIdleCallback || ((run) => setTimeout(run, 1000));

let hlsLoading = null;

function loadHls() {
  hlsLoading ||= new Promise((done, failed) => {
    const src = new URL("./vendor/hls.min.js", import.meta.url).href;
    document.head.append(el("script", { src, onload: () => done(window.Hls), onerror: failed }));
  });
  return hlsLoading;
}

function pauseOthers(playing) {
  for (const video of document.querySelectorAll("video")) {
    if (video !== playing) video.pause();
  }
}
