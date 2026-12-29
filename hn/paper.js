// Stands in for the server in the Hacker News paper: remembers in this browser what was read or skipped.

(() => {
  const LISTED = [{"id": "51092820", "title": "Tell HN: I am still not convinced"}, {"id": "51097445", "title": "Removing a fraud prevention test from Claude"}, {"id": "51093851", "title": "Check if Claude Desktop's hidden device check ran on your computer"}, {"id": "51093837", "title": "Time to DeClaude"}, {"id": "51093501", "title": "Linux man-pages are no longer maintained due to lack of funding"}, {"id": "51093131", "title": "The Mind of a DeepSeek Engineer"}, {"id": "51090253", "title": "Geoffrey Hinton wants open weights banned"}, {"id": "51102198", "title": "Sony updates PlayStation privacy policy with AI rules users can't opt out of"}, {"id": "51098769", "title": "Every \"rogue AI\" incident was prompted to go rogue"}, {"id": "51097527", "title": "OpenRouter for Uncensored Models"}, {"id": "51104011", "title": "Google says attacker copied Gemini 4 Hydrogen and Carbon code"}, {"id": "51092981", "title": "What will enter the public domain in 2027?"}, {"id": "51103021", "title": "Ask HN: Why Build a Software Factory?"}, {"id": "51100230", "title": "Ask HN: Did Anthropic succeed in their quest to become the most hated company?"}, {"id": "51089986", "title": "Doomerism is more exhausting than AI"}, {"id": "51093184", "title": "Tell HN: Read more \"noob\" stories and comments"}, {"id": "51094636", "title": "Stem Fission, a new music source separation model"}, {"id": "51102981", "title": "CeDesk\u2013 MIT-licensed, self-hosted alternative to Freshdesk and Intercom"}];  // {id, title} in list order; the build fills it in
  const DAY = "2026-12-29";  // of this paper; the build fills it in
  const EARLIER = "<p>Earlier days: <a href=\"/hn/2026-12-28/\">December 28</a> \u00b7 <a href=\"/hn/2026-12-27/\">December 27</a> \u00b7 <a href=\"/hn/2026-12-26/\">December 26</a> \u00b7 <a href=\"/hn/2026-12-25/\">December 25</a></p>";  // the line of links to earlier days; the build fills it in
  const LIST = "/hn/list.json";
  const KEEP = 200;  // read stories to remember
  const element = document.getElementById("data");
  const data = JSON.parse(element.textContent);
  const load = () => {
    try { return JSON.parse(localStorage.getItem("hn-read")) || {}; } catch { return {}; }
  };
  const store = (read) => {
    try { localStorage.setItem("hn-read", JSON.stringify(Object.fromEntries(Object.entries(read).slice(-KEEP)))); } catch { /* Storage can be blocked; the paper then forgets. */ }
  };
  const mark = (id, how) => {
    const read = load();
    if (how) read[`s${id}`] ||= how;
    else delete read[`s${id}`];
    store(read);
  };
  const howRead = (id) => load()[`s${id}`] || "";

  /** The pages were made in the morning; ages count from now. */
  const age = (when) => {
    const hours = Math.max(0, (Date.now() - Date.parse(when.replace(",", ""))) / 3600e3);
    return hours < 1 ? "now" : hours < 48 ? `${Math.floor(hours)}h ago` : `${Math.floor(hours / 24)}d ago`;
  };
  const markRead = (list) => {
    delete list.kept_n;  // the paper keeps nothing
    list.more = 0;
    list.today = DAY;
    list.session = { ...list.session, missing: false, failing: false };
    for (const post of list.posts) {
      post.how = howRead(post.id);
      if (post.when) post.age = age(post.when);
      if (post.how && post.lead) list.top_ids.push(post.id);
    }
    return list;
  };
  if (data.posts) markRead(data);
  if (data.post) {
    delete data.kept;
    mark(data.post.id, "open");
    if (data.post.when) data.post.age = age(data.post.when);
    const at = LISTED.findIndex((post) => post.id === data.post.id);
    const isLeft = (post) => !howRead(post.id);
    data.left = LISTED.filter(isLeft).length;
    data.next = [...LISTED.slice(at + 1), ...LISTED.slice(0, at + 1)].find(isLeft) || null;
  }
  element.textContent = JSON.stringify(data);

  const send = window.fetch.bind(window);
  window.fetch = async (path, options) => {
    if (path === LIST) return Response.json(markRead(await (await send(path)).json()));
    if (!options || options.method !== "POST") return send(path, options);
    const change = /\/posts\/(\w+)\/(skip|unskip)$/.exec(path);
    if (change) mark(change[1], change[2] === "skip" ? "skip" : "");
    return change ? Response.json({}) : Response.json({ error: "The paper does not have this. Your own Langosta does." }, { status: 400 });
  };

  if (!data.posts) return;
  const foot = document.createElement("footer");
  foot.className = "paper-foot";
  foot.innerHTML = `<div><h2>This is the last page.</h2>
    <p>The next paper comes tomorrow morning, <a href="/hn/feed.xml">by RSS</a> too.</p>
    ${EARLIER}
    <p>I make the same thing for Reddit. <a href="/">Langosta</a> puts the posts that stand out in your subs on one list, on your own computer.
    If you like that it ends, <a href="/#coffee">buy me a coffee</a>.</p>
    <p class="small">No ads, no tracking, no account. Not connected to Hacker News or Y Combinator.</p></div>`;
  addEventListener("DOMContentLoaded", () => document.body.append(foot));
})();
