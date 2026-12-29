// The bookmark that keeps a post: on a post's bar, beside a row of the list, and on the page of kept posts.

import { el } from "./dom.js";
import { sign } from "./icons.js";
import { toast } from "./toast.js";

const TOAST_MS = 3200; // long enough to reach its link

/** A bookmark that is full while the post is kept. It turns at once, and back if the server says no. `onchange` hears what is true now. */
export function keepButton(post, { className = "", onchange = () => {}, says = true } = {}) {
  const button = el("button", { class: `keep ${className}`, onclick: () => set(button.getAttribute("aria-pressed") !== "true") }, sign("keep"));
  const show = (isKept) => {
    button.setAttribute("aria-pressed", String(isKept));
    button.setAttribute("aria-label", `Keep ${post.title}`);
    const day = post.kept_at ? ` on ${new Date(post.kept_at).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" })}` : "";
    button.title = isKept ? `Kept${day}. Click to let it go` : "Keep it, with its comments";
  };
  async function set(isKept) {
    show(isKept);
    button.classList.toggle("just-kept", isKept);
    if (!isKept) document.querySelector(".set-toast")?.remove(); // it may still say "Kept"
    const response = await fetch(`/hn/posts/${post.id}/${isKept ? "keep" : "drop"}`, { method: "POST" }).catch(() => null);
    if (!response?.ok) {
      show(!isKept);
      return toast(isKept ? "Could not keep it. Try again." : "Could not let it go. Try again.");
    }
    post.kept = isKept;
    onchange(isKept);
    if (isKept && says && button.getAttribute("aria-pressed") === "true") toast([el("b", {}, sign("keep")), "Kept", el("a", { href: "/kept" }, "See all")], TOAST_MS);
  }
  show(Boolean(post.kept));
  return button;
}
