// Stands in for the server in the demo: remembers in this tab what was read and what a read post does, and answers changes.

(() => {
  const LISTED = [];  // {id, sub, title} in list order; the build fills it in
  const LIST = "/demo/list.json";
  const SETTINGS = "/demo/settings.json";
  const picture = new URLSearchParams(location.search).get("picture");  // set while the front page's pictures are taken
  const element = document.getElementById("data");
  const data = JSON.parse(element.textContent);
  const recall = (name) => {
    try { return JSON.parse(sessionStorage.getItem(name)); } catch { return null; }
  };
  const store = (name, value) => {
    try { sessionStorage.setItem(name, JSON.stringify(value)); } catch { /* Storage can be blocked; the demo then forgets. */ }
  };
  const kept = () => recall("demo-read") || {};
  const read = kept();
  const remember = (id, how) => {
    read[id] ||= how;
    store("demo-read", read);
  };
  const forget = (id) => {
    delete read[id];
    store("demo-read", read);
  };
  const withStyle = (settings) => {
    settings.read_style = recall("demo-style") || settings.read_style;
    return settings;
  };

  const paused = new Set(recall("demo-off") || []);
  const pause = (sub, off) => {
    if (off) paused.add(sub.toLowerCase());
    else paused.delete(sub.toLowerCase());
    store("demo-off", [...paused]);
  };
  const isPaused = ({ sub }) => paused.has(sub.toLowerCase());
  const markPaused = (settings) => settings.subs.forEach((sub) => { sub.off = isPaused(sub); });

  const markRead = (list) => {
    delete list.kept_n;  // the demo keeps nothing
    list.posts = list.posts.filter((post) => !isPaused(post));
    withStyle(list);
    list.more = 0;  // the demo has no other posts to bring
    for (const post of list.posts) {
      post.leaves = new Date(Date.now() + 12 * 3600e3).toISOString();
      post.how = read[post.id] || "";
      if (post.how && post.lead) list.top_ids.push(post.id);
    }
    return list;
  };
  if (picture === "read") read.lines1 = "open";
  if (picture === "topics") Object.assign(data.places.slots, { tech: 8, science: 3, news: 5, money: 2 });
  if (data.posts) markRead(data);
  if (data.places) {
    delete data.has_feed;
    withStyle(data.places);
    markPaused(data);
  }
  if (data.post) {
    delete data.kept;
    remember(data.post.id, "open");
    const at = LISTED.findIndex((post) => post.id === data.post.id);
    const isLeft = (post) => !read[post.id] && !isPaused(post);
    data.left = LISTED.filter(isLeft).length;
    data.next = [...LISTED.slice(at + 1), ...LISTED.slice(0, at + 1)].find(isLeft) || null;
  }
  element.textContent = JSON.stringify(data);

  const send = window.fetch.bind(window);
  window.fetch = async (path, options) => {
    if (path === LIST) {
      Object.assign(read, kept());  // posts opened since this page was left
      return Response.json(markRead(await (await send(path)).json()));
    }
    if (path === SETTINGS) {
      const settings = await (await send(path)).json();
      withStyle(settings.places);
      delete settings.has_feed;
      markPaused(settings);
      return Response.json(settings);
    }
    const watched = /\/posts\/(\w+)\/media\.json$/.exec(path);
    if (watched) remember(watched[1], "open");
    if (!options || options.method !== "POST") return send(path, options);
    const skipped = /\/posts\/(\w+)\/skip$/.exec(path);
    if (skipped) remember(skipped[1], "skip");
    const undone = /\/posts\/(\w+)\/unskip$/.exec(path);
    if (undone) forget(undone[1]);
    const switched = /\/subs\/(\w+)\/(on|off)$/.exec(path);
    if (switched) pause(switched[1], switched[2] === "off");
    const keeps = skipped || undone || switched;
    const change = path === "/demo/settings" ? JSON.parse(options.body) : {};
    if (change.read_style) {
      store("demo-style", change.read_style);
      return Response.json({ places: withStyle(data.places), sizes: data.sizes });
    }
    const refusal = "The demo does not save this one. Your own Langosta keeps every change.";
    if (path.endsWith("/remove")) return new Response(refusal, { status: 400 });
    return Response.json(keeps ? {} : { error: refusal });
  };

  addEventListener("click", (event) => {
    if (event.target.closest?.(".apart-btn")) {
      event.stopPropagation();
      alert("The demo keeps this story in one piece. In your own Langosta the post leaves it and gets its own place on the list.");
      return;
    }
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
  const views = {  // small pictures: what stands at the top, and what is out of the way
    read: ["", ".home-head, .topic.lead, .sec-label { display: none !important; } .home-wrap { padding-top: 0 !important; margin-top: -4px !important; }"],
    answers: [".cm.d0 .cm .cm", ".bar, .outline { display: none !important; } .fab { width: auto !important; height: auto !important; padding: 8px 14px !important; font-size: 14px !important; } .fab span { display: inline !important; }"],
    topics: ["", ".set-head, .set-jump, .set-page section:not(#topics-and-subs, .topic), .set-page footer, .set-title, .set-sub, .set-topics > form, .topic-tools, .topic-crowd { display: none !important; } .set-page, .set-topics { margin-top: 0 !important; padding-top: 0 !important; }"],
  };
  if (views[picture]) {
    const [top, looks] = views[picture];
    localStorage.setItem("layout", "stack");
    document.head.append(Object.assign(document.createElement("style"), { textContent: looks }));
    let moved = 0;  // not scrolled: Chromium's screenshots do not follow
    if (top) setInterval(() => {
      const off = (document.querySelector(top)?.getBoundingClientRect().top ?? 14) - 14;
      if (Math.abs(off) > 1) document.querySelector(".talk-inner").style.marginTop = `${moved -= off}px`;
    }, 200);
  }
  if (picture !== null) return;
  const note = document.createElement("a");
  note.href = "/";
  note.textContent = "Demo · About Langosta";
  note.style.cssText = "position:fixed;left:16px;bottom:16px;z-index:90;padding:8px 14px;border-radius:99px;font:600 13px var(--sans);"
    + "background:var(--ink);color:var(--bg);text-decoration:none;box-shadow:0 4px 16px rgb(0 0 0 / .25)";
  const foot = document.createElement("p");  // under the list
  foot.innerHTML = 'Every post, comment and article here is made up. Want it with real news? <a href="/hn/" style="color:var(--ink);text-decoration:underline">Read today\'s HN Paper</a>, the same list with Hacker News on it.';
  foot.style.cssText = "max-width:940px;margin:0 auto;padding:var(--sp-5) var(--sp-4) 72px;font-size:var(--fs-ui);line-height:1.5;color:var(--muted)";
  addEventListener("DOMContentLoaded", () => document.body.append(...(data.posts ? [foot] : []), note));
})();
