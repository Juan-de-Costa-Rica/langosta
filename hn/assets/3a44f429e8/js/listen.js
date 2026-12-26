// Reads an article aloud: the server voices it in short pieces, fetched in order while the earlier ones play.

import { data } from "./dom.js";
import { sign } from "./icons.js";
import { miniPlayer } from "./listen-controls.js";
import { silence } from "./silence.js";
import { local } from "./storage.js";

const RATES = [1, 1.15, 1.3, 1.5, 0.9];
/** Pieces to have ready beyond the one playing. */
const AHEAD = 3;

/** What the whole page shares: the controls, the articles that have one, and the player's state. */
export const player = {
  /** A story page has a bar per source, so each control answers only for its own `pid`. */
  controls: [],
  articles: new Map(),
  /** null before the first Listen. `playingPiece` is true while the audio holds piece `i`, not the unlocking silence. */
  state: null,
  /** The mini-player, or null before it is first needed. */
  mini: null,
  addControl(control) {
    this.controls.push(control);
    draw();
  },
};

/** The chosen speed; 1.15 until one is chosen. */
function rate() {
  const saved = Number(local.getItem("listen-rate"));
  return RATES.includes(saved) ? saved : 1.15;
}

const isLive = (state) => Boolean(state && ["playing", "paused", "loading"].includes(state.name));
const lengthOf = (pieces) => pieces.reduce((total, piece) => total + (piece.c || 1), 0);

/** Move the mini-player's bar and time left. Progress counts characters. */
function progress() {
  const { state, mini } = player;
  if (!state || !mini || !state.pieces.length) return;
  const total = lengthOf(state.pieces);
  const audio = state.audio;
  const current = state.pieces[state.i] || { c: 0 };
  const part = state.playingPiece && audio.duration > 0 ? Math.min(1, audio.currentTime / audio.duration) : 0;
  const done = lengthOf(state.pieces.slice(0, state.i)) + part * (current.c || 1);
  mini.fill.style.width = `${(100 * done / total).toFixed(1)}%`;
  // About 15 characters make a second of speech at 1x.
  const seconds = Math.round((total - done) / 15 / rate());
  mini.left.textContent = seconds >= 50 ? `${Math.round(seconds / 60)} min left` : "almost done";
}

/** Jump to a share (0 to 1) of the article's length. */
export function seek(share) {
  const state = player.state;
  if (!state || !state.pieces.length) return;
  const target = share * lengthOf(state.pieces);
  let passed = 0;
  let i = 0;
  while (i < state.pieces.length - 1 && passed + (state.pieces[i].c || 1) <= target) passed += state.pieces[i++].c || 1;
  jump(i);
}

/** Scroll the visible copy of the article to the paragraph being read. */
export function showSpoken() {
  const spoken = [...document.querySelectorAll(".ls-on")].find((element) => element.offsetParent !== null);
  if (spoken) spoken.scrollIntoView({ behavior: "smooth", block: "center" });
}

function draw() {
  drawControls();
  drawMini();
  markSpoken();
}

function drawControls() {
  const state = player.state;
  const label = { loading: ["pause", "Starting…"], playing: ["pause", "Pause"], paused: ["play", "Resume"] }[state && state.name] || ["play", "Listen"];
  for (const control of player.controls) {
    const mine = state && state.pid === control.pid ? state : null;
    let [icon, text] = ["play", "Listen"];
    if (mine) [icon, text] = mine.name === "loading" && mine.i > 0 ? ["pause", "Pause"] : label;
    control.play.replaceChildren(sign(icon), text);
    control.play.classList.toggle("on", Boolean(mine && ["playing", "loading"].includes(mine.name)));
    if (control.rate) control.rate.textContent = `${rate()}×`;
    if (control.note) control.note.textContent = mine ? mine.note : "";
  }
}

/** Whether the article's own Listen bar can be seen, which makes the mini-player a second one. */
function isBarOnScreen(pid) {
  return player.controls.some(({ pid: other, note, play }) => {
    if (other !== pid || !note || !play.checkVisibility() || play.closest("[inert]")) return false;
    const { top, bottom } = play.getBoundingClientRect();
    return bottom > 0 && top < innerHeight;
  });
}

export function drawMini() {
  const state = player.state;
  const live = isLive(state);
  if (!live && !player.mini) return;
  const mini = (player.mini ||= miniPlayer());
  mini.el.hidden = !live || isBarOnScreen(state.pid);
  if (!live) return;
  mini.play.replaceChildren(sign(state.name === "paused" ? "play" : "pause"));
  mini.play.classList.toggle("wait", state.name === "loading");
  const article = player.articles.get(state.pid);
  mini.title.textContent = article ? article.title : "";
  mini.rate.textContent = `${rate()}×`;
  progress();
}

function markSpoken() {
  document.querySelectorAll(".ar-body p.ls-on, .ar-title.ls-on").forEach((element) => element.classList.remove("ls-on"));
  const state = player.state;
  if (!isLive(state) || !state.pieces[state.i]) return;
  const paragraph = state.pieces[state.i].p;
  // Paragraph -1 is the title.
  const scope = `.ar[data-pid="${state.pid}"]`;
  const selector = paragraph < 0 ? `${scope} .ar-title` : `${scope} .ar-body p[data-i="${paragraph}"]`;
  document.querySelectorAll(selector).forEach((element) => element.classList.add("ls-on"));
}

/** The Listen button: start, pause, resume, or start again after the end. */
export async function toggle(pid) {
  const before = player.state;
  if (before && before.pid !== pid) stop(); // another article: this one takes its place
  const old = player.state;
  if (old && old.name === "playing") { old.audio.pause(); return; }
  if (old && old.name === "paused") { if (old.playingPiece) old.audio.play(); else playOrWait(); return; }
  // Waiting for the first piece, a second click gives up; later it pauses.
  if (old && old.name === "loading" && old.i === 0) { stop(); return; }
  if (old && old.name === "loading") { old.name = "paused"; draw(); return; }
  if (old && old.name === "done") { jump(0); return; }
  const audio = before ? before.audio : new Audio();
  // Browsers block sound a script starts later, so the click unlocks the element with silence.
  audio.src = silence();
  audio.play().catch(() => {});
  const state = { pid, pieces: [], i: 0, urls: new Map(), busy: false, name: "loading", audio, note: "Asking the voice…", playingPiece: false };
  player.state = state;
  if (!audio.dataset.wired) wire(audio);
  draw();
  try {
    const response = await fetch(`/hn/posts/${pid}/speech.json`);
    if (!response.ok) throw new Error("nothing to read aloud");
    state.pieces = (await response.json()).pieces;
  } catch (error) {
    fail(state, String(error.message || error));
    return;
  }
  if (player.state !== state) return;
  mediaSession();
  pump();
}

function wire(audio) {
  audio.dataset.wired = "1";
  audio.addEventListener("ended", () => {
    const state = player.state;
    // The unlocking silence ends too; only a real piece moves the player on.
    if (!state || !state.playingPiece) return;
    state.playingPiece = false;
    URL.revokeObjectURL(state.urls.get(state.i) || "");
    state.urls.delete(state.i);
    state.i += 1;
    if (state.i >= state.pieces.length) { state.name = "done"; state.note = "The end."; draw(); return; }
    playOrWait();
  });
  audio.addEventListener("timeupdate", progress);
  audio.addEventListener("pause", () => {
    const state = player.state;
    if (state && state.name === "playing" && !audio.ended) { state.name = "paused"; draw(); }
  });
  audio.addEventListener("play", () => {
    const state = player.state;
    if (state && state.name === "paused") { state.name = "playing"; draw(); }
  });
}

/** Play the current piece when it is here, else wait for it. */
function playOrWait() {
  const state = player.state;
  const url = state.urls.get(state.i);
  if (!url) {
    state.name = "loading";
    if (state.i) state.note = "Waiting for the voice…";
    draw();
    pump();
    return;
  }
  const audio = state.audio;
  audio.src = url;
  // A new source resets the speed to the default one, so set both.
  audio.defaultPlaybackRate = audio.playbackRate = rate();
  state.playingPiece = true;
  state.name = "playing";
  state.note = `${state.i + 1} / ${state.pieces.length}`;
  audio.play().catch((error) => fail(state, "the browser would not play it: " + error.name));
  draw();
  pump();
}

/** Fetch the next missing piece, one at a time and in order. */
async function pump() {
  const state = player.state;
  if (!state || state.busy || ["error", "done"].includes(state.name)) return;
  let next = state.i;
  while (next < state.pieces.length && next <= state.i + AHEAD && state.urls.has(next)) next++;
  if (next >= state.pieces.length || next > state.i + AHEAD) return;
  state.busy = true;
  try {
    const response = await fetch(`/hn/posts/${state.pid}/speech/${next}.mp3`);
    if (!response.ok) throw new Error(response.status === 503 ? "the voice is off right now" : `the server said ${response.status}`);
    const url = URL.createObjectURL(await response.blob());
    // A jump may have moved past this piece while it was made.
    if (player.state === state && next >= state.i) state.urls.set(next, url);
    else URL.revokeObjectURL(url);
  } catch (error) {
    state.busy = false;
    // A piece further ahead is asked for again when its turn comes.
    if (next === state.i && !state.playingPiece) fail(state, String(error.message || error));
    return;
  }
  state.busy = false;
  if (player.state !== state) return;
  if (next === state.i && state.name === "loading") playOrWait();
  else pump();
}

export function jump(i) {
  const state = player.state;
  if (!state) return;
  state.audio.pause();
  state.playingPiece = false;
  for (const [piece, url] of state.urls) {
    if (piece < i) { URL.revokeObjectURL(url); state.urls.delete(piece); }
  }
  state.i = i;
  state.name = "loading";
  playOrWait();
}

export function stop() {
  const state = player.state;
  if (!state) return;
  state.audio.pause();
  for (const url of state.urls.values()) URL.revokeObjectURL(url);
  player.state = null;
  draw();
}

export function nextRate() {
  const next = RATES[(RATES.indexOf(rate()) + 1) % RATES.length];
  local.setItem("listen-rate", String(next));
  if (player.state) player.state.audio.defaultPlaybackRate = player.state.audio.playbackRate = next;
  draw();
}

function fail(state, why) {
  if (player.state !== state) return;
  state.audio.pause();
  for (const url of state.urls.values()) URL.revokeObjectURL(url);
  state.name = "error";
  state.note = `Can't read it aloud: ${why}.`;
  draw();
  player.state = null;
  // The note stays on the bars until the next Listen.
  for (const control of player.controls) if (control.note && control.pid === state.pid) control.note.textContent = state.note;
}

/** The lock screen and headset buttons: play, pause, next and previous paragraph. */
function mediaSession() {
  const article = player.state && player.articles.get(player.state.pid);
  if (!("mediaSession" in navigator) || !article) return;
  const session = navigator.mediaSession;
  session.metadata = new MediaMetadata({ title: article.title, artist: article.site, artwork: article.image ? [{ src: article.image }] : [] });
  session.setActionHandler("play", () => player.state && player.state.audio.play());
  session.setActionHandler("pause", () => player.state && player.state.audio.pause());
  const skipParagraph = (direction) => {
    const state = player.state;
    if (!state) return;
    const current = state.pieces[state.i] ? state.pieces[state.i].p : -1;
    const i = direction > 0
      ? state.pieces.findIndex((piece) => piece.p > current)
      : state.pieces.findIndex((piece) => piece.p === Math.max(-1, current - 1));
    if (i >= 0) jump(i);
  };
  session.setActionHandler("nexttrack", () => skipParagraph(1));
  session.setActionHandler("previoustrack", () => skipParagraph(-1));
}

// Key l: the article playing, else this post's own once it has loaded.
document.addEventListener("keydown", (e) => {
  if (e.key !== "l" || e.ctrlKey || e.metaKey || e.altKey || ["INPUT", "TEXTAREA"].includes(e.target.tagName)) return;
  if (player.state) toggle(player.state.pid);
  else if (data.post && player.articles.has(data.post.id)) toggle(data.post.id);
});
