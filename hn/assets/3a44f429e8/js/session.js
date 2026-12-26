// The Reddit session: whether one is needed, until when it lasts, and the box that takes a new one.

import { data, el } from "./dom.js";
import { post } from "./requests.js";

const SOON_DAYS = 14;

/** Whether a session could help right now: Reddit refuses, and this server can store one. */
export const wantsSession = () => data.session.failing && data.session.can_change;

/** A sentence about the session, and the form when this server can store one. `onSaved` runs after a new one is stored. */
export function sessionPart(onSaved) {
  const session = data.session;
  if (!session.can_change) return [el("p", { class: "set-help" }, "The Reddit login is set up in redlib, not here.")];
  return [el("p", { class: "set-help" }, stateOf(session)), howTo(session.failing), sessionForm(session, onSaved)];
}

function stateOf({ missing, failing, expires }) {
  if (missing && failing) return "Reddit is turning away visitors without a login right now. With the session of a Reddit account, Langosta can still read.";
  if (missing) return "None, and none is needed while posts load. At times Reddit turns away visitors without a login; a session gets past that.";
  const end = expires ? new Date(expires + "T12:00:00") : null;
  const day = end ? end.toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" }) : "";
  if (failing) return "Posts are not loading right now. If this lasts, the session may have ended: paste a new one.";
  if (end && end - Date.now() < SOON_DAYS * 86400e3) return `One is saved, but it ends on ${day}. Paste a new one before then.`;
  return end ? `One is saved. It ends on ${day}.` : "One is saved.";
}

function howTo(open) {
  return el("details", { class: "how-to", open: open ? "" : null },
    el("summary", {}, "How to get one"),
    el("ol", {},
      el("li", {}, "Log in to reddit.com in this browser. Use a spare account, not your main one."),
      el("li", {}, "Open the developer tools (F12), then Application, or Storage in Firefox, then Cookies, then reddit.com."),
      el("li", {}, "Copy the value of ", el("code", {}, "reddit_session"), " and paste it below."),
      el("li", {}, "Do not log out of that account: logging out ends the session. Close the tab instead.")));
}

function sessionForm(session, onSaved) {
  const input = el("input", { type: "password", placeholder: "reddit_session", autocomplete: "off", "aria-label": "Reddit session" });
  const button = el("button", { class: session.failing ? "main-btn" : "tool", type: "submit" }, "Save and try it");
  const say = el("span", { class: "muted form-note", role: "status" });
  const save = async (event) => {
    event.preventDefault();
    button.disabled = true;
    say.textContent = "Trying it with Reddit. This takes about half a minute…";
    const answer = await post("/hn/session", { cookie: input.value });
    button.disabled = false;
    if (answer.error) say.textContent = answer.error;
    else onSaved();
  };
  return el("form", { class: "set-form", onsubmit: save }, input, button, say);
}
