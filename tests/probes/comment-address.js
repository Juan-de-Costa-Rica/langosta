// An address that ends in a comment's id opens the page at that comment, far down a long thread too.

import { report, until, wait } from "./common.js";

async function check() {
  const comment = () => document.querySelector(location.hash);
  await until(comment);
  await wait(500);
  const top = Math.round(comment().getBoundingClientRect().top);
  if (top <= 0 || top >= 300) return `the comment is at ${top}`;
  // After the page has loaded, the browser goes to a comment only when it is there: it may not wait for the pieces.
  document.querySelector(".cm-tools .tool").click();
  return comment() ? "ok" : "the comment is not in the first piece";
}

check().then(report, (error) => report(String(error)));
