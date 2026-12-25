// Stands in for the server in the Hacker News paper: remembers in this browser what was read or skipped.

(() => {
  const LISTED = [];  // {id, title} in list order; the build fills it in
  const DAY = "";  // of this paper; the build fills it in
  const EARLIER = "";  // the line of links to earlier days; the build fills it in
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

  /** "Read it here" shows the site's own page in place of its start, and puts the start back. */
  document.addEventListener("click", (event) => {
    const button = event.target.closest(".read-here");
    if (!button) return;
    const article = button.closest(".ar");
    const isOpen = article.classList.toggle("reads-here");
    button.textContent = isOpen ? "Close the page" : "Read it here";
    if (!isOpen) return article.querySelector(".site-page").remove();
    const page = document.createElement("iframe");
    Object.assign(page, { className: "site-page", title: button.dataset.site, referrerPolicy: "no-referrer", src: button.dataset.page });
    page.setAttribute("sandbox", "allow-scripts allow-same-origin allow-forms allow-popups allow-popups-to-escape-sandbox");
    button.before(page);
  });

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
