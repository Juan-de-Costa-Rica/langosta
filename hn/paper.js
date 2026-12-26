// Stands in for the server in the Hacker News paper: remembers in this browser what was read or skipped.

(() => {
  const LISTED = [{"id": "51053147", "title": "Ask HN: What fiction books have you been reading in 2026?"}, {"id": "51054158", "title": "End of an Era"}, {"id": "51052051", "title": "Freenet 1.0"}, {"id": "51053188", "title": "Anthropic employee confirms Opus 5.6's paranoia about rules and guardrails"}, {"id": "51058031", "title": "Abandonment of safe medical advice by LLMs under patient resistance"}, {"id": "51054983", "title": "Evil Attractor States in LLMs"}, {"id": "51060623", "title": "Lost our home in Georgia to eminent domain for a data center"}, {"id": "51059804", "title": "London's facial recognition cameras blur the lines between security and privacy"}, {"id": "51053511", "title": "Daedlock/hyperbox: Hyper fast email client. Linux, macOS and Windows"}, {"id": "51055600", "title": "Bash is the only tool a coding agent needs"}, {"id": "51056347", "title": "Claude Opus 5.6 takes the #1 spot on the Artificial Analysis Intelligence Index"}, {"id": "51050669", "title": "Inference Cooperative"}, {"id": "51050528", "title": "Ask HN: Does Anthropic use opted-out Claude traces to build RL environments?"}, {"id": "51060903", "title": "Ask HN: When was last time AI answered you honestly \"I Don't know\""}, {"id": "51061126", "title": "Ask HN: Why are phone networks not compromised yet?"}, {"id": "51050983", "title": "Ask HN: Christmas HN Edition?"}, {"id": "51059526", "title": "Touch screens for Home Assistant \u2013 esphome / lvgl"}, {"id": "51051509", "title": "Kiri \u2013 macOS text editor with SSH, GB files, and live Markdown preview"}];  // {id, title} in list order; the build fills it in
  const DAY = "2026-12-26";  // of this paper; the build fills it in
  const EARLIER = "<p>Earlier days: <a href=\"/hn/2026-12-25/\">December 25</a></p>";  // the line of links to earlier days; the build fills it in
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
