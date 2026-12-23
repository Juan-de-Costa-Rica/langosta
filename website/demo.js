// Stands in for the server in the demo: remembers what was read in this tab, and answers changes.

(() => {
  const LISTED = [];  // {id, title} in list order; the build fills it in
  const LIST = "/demo/list.json";
  const picture = new URLSearchParams(location.search).get("picture");  // set while the front page's pictures are taken
  const element = document.getElementById("data");
  const data = JSON.parse(element.textContent);
  const kept = () => {
    try { return JSON.parse(sessionStorage.getItem("demo-read") || "{}"); } catch { return {}; }
  };
  const read = kept();
  const remember = (id, how) => {
    read[id] ||= how;
    try { sessionStorage.setItem("demo-read", JSON.stringify(read)); } catch { /* Storage can be blocked; the demo then forgets. */ }
  };

  const markRead = (list) => {
    for (const post of list.posts || []) {
      post.leaves = new Date(Date.now() + 12 * 3600e3).toISOString();
      post.how = read[post.id] || "";
      if (post.how && post.lead) list.top_ids.push(post.id);
    }
    return list;
  };
  markRead(data);
  if (data.post) {
    remember(data.post.id, "open");
    const at = LISTED.findIndex((post) => post.id === data.post.id);
    data.left = LISTED.filter((post) => !read[post.id]).length;
    data.next = [...LISTED.slice(at + 1), ...LISTED.slice(0, at + 1)].find((post) => !read[post.id]) || null;
  }
  element.textContent = JSON.stringify(data);

  const send = window.fetch.bind(window);
  window.fetch = async (path, options) => {
    if (path === LIST) {
      Object.assign(read, kept());  // posts opened since this page was left
      return Response.json(markRead(await (await send(path)).json()));
    }
    if (!options || options.method !== "POST") return send(path, options);
    const skipped = /\/posts\/(\w+)\/skip$/.exec(path);
    if (skipped) remember(skipped[1], "skip");
    const keeps = skipped || /\/(on|off)$/.test(path);
    const refusal = "This is a demo, so nothing is saved. Your own Langosta keeps every change.";
    if (path.endsWith("/remove")) return new Response(refusal, { status: 400 });
    return Response.json(keeps ? {} : { error: refusal });
  };

  addEventListener("click", (event) => {
    const link = event.target.closest?.("a[href]");
    if (!link || !link.hostname.endsWith(".example")) return;
    event.preventDefault();
    alert("This site is made up, like every post in the demo.");
  }, true);

  if (picture === "comments") {  // a story's subs and comments, without the article
    localStorage.setItem("layout", "stack");
    const style = document.createElement("style");
    style.textContent = ".bar, .inline-src, .open-src, .outline, .fab { display: none !important; }";
    document.head.append(style);
    const fold = setInterval(() => {  // replies folded, so that every sub is in sight
      const button = [...document.querySelectorAll(".story-slot button")].find((one) => one.textContent === "Fold replies");
      if (!button || !document.querySelector(".cm.has-sub")) return;
      clearInterval(fold);
      button.click();
    }, 50);
  }
  if (picture !== null) return;
  const note = document.createElement("a");
  note.href = "/";
  note.textContent = "Demo · About Langosta";
  note.style.cssText = "position:fixed;left:16px;bottom:16px;z-index:90;padding:8px 14px;border-radius:99px;font:600 13px var(--sans);"
    + "background:var(--ink);color:var(--bg);text-decoration:none;box-shadow:0 4px 16px rgb(0 0 0 / .25)";
  addEventListener("DOMContentLoaded", () => document.body.append(note));
})();
