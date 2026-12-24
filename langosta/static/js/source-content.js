// What another post of a story brings as a source: an article, a video, pictures or its text.

import { el } from "./dom.js";
import { articleView, copyNote, readTime } from "./article.js";
import { picture } from "./gif.js";
import { richText } from "./text.js";
import { leadsToFile, outsideCard, outsidePlayer } from "./outside-players.js";
import { videoPlayer } from "./video.js";

const isOutside = (url) => Boolean(url) && !url.startsWith("/") && !/(^|\.)reddit\.com|redd\.it/.test(url);
const hostOf = (url) => (url.match(/^https?:\/\/(?:www\.)?([^/]+)/) || [])[1];

/** Its site, "GIF", "video", "picture" or "text". */
export function sourceLabel(post) {
  if (post.gif) return "GIF";
  if (post.video || leadsToFile(post.link) || outsidePlayer(post.link)) return "video";
  if (post.image && !isOutside(post.link)) return "picture";
  if (!isOutside(post.link)) return "text";
  return (post.domain && !post.domain.startsWith("self.") ? post.domain : hostOf(post.link)) || "link";
}

const articles = new Map();

/** Posts that link one page load it once; a failed load is tried again. */
function articleOf(post) {
  const key = post.page || post.id;
  if (!articles.has(key)) {
    const loading = fetch(`/posts/${post.id}/article.json`).then((response) => response.json()).then((article) => {
      if (article.error) throw new Error(article.error);
      return article;
    });
    loading.catch(() => articles.delete(key));
    articles.set(key, loading);
  }
  return articles.get(key);
}

/** {make, label}: `make` builds fresh elements each call. Throws when there is nothing to show. */
export async function sourceFor(post, storyThread) {
  if (post.image || post.video || leadsToFile(post.link)) return mediaSource((await storyThread(post.id)).post || {}, post.id);
  const outside = outsidePlayer(post.link);
  if (outside) return { make: () => [outsideCard(outside, post)] };
  if (!isOutside(post.link)) {
    const body = ((await storyThread(post.id)).post || {}).body;
    if (!body) throw new Error("this post has only a title");
    return { make: () => [richText("md pp-body", body)], label: `r/${post.sub} · text` };
  }
  const article = await articleOf(post);
  return { make: () => [articleView(article, post.id)], label: `${article.site}${copyNote(article)} · ${readTime(article)}` };
}

function mediaSource(found, id) {
  let pictures = found.image ? [found.image] : [];
  if (found.gallery && found.gallery.length) pictures = found.gallery;
  if (!found.video && !pictures.length) throw new Error("the video is not there any more");
  const make = () => (found.video
    ? [videoPlayer(found, id, { className: "big-img" })]
    : pictures.map((url) => picture(url, "big-img")));
  return { make };
}
