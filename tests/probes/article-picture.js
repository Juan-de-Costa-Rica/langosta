// The main picture of an article shows whole beside the comments: never cut, and at most a good half of the window high.

import { appModule, report } from "./common.js";

const picture = (width, height) => "data:image/svg+xml," + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}"/>`);

async function check() {
  const { articleView } = await appModule("article.js");
  const pane = document.querySelector(".src-inner");
  for (const [width, height] of [[600, 900], [1600, 900], [300, 300], [2400, 300]]) {
    const view = articleView({ title: "The bridge", site: "Post", url: "https://example.com/", words: 300, paragraphs: ["Words."], image: picture(width, height) }, "bridge1");
    pane.replaceChildren(view);
    const shown = view.querySelector(".ar-img");
    await shown.decode();
    const { width: wide, height: high } = shown.getBoundingClientRect();
    if (Math.abs(wide / high - width / height) > 0.05 * width / height) return `${width} x ${height} is cut to ${wide} x ${high}`;
    if (high > innerHeight * 0.6 || wide > pane.clientWidth) return `${width} x ${height} takes ${wide} x ${high}`;
  }
  return "ok";
}

check().then(report, (error) => report(String(error)));
