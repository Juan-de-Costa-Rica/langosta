// The entry point: draws the page the body class names.

import { keptPage } from "./kept.js";
import { listPage } from "./list.js";
import { postPage } from "./post-page.js";
import { settingsPage } from "./settings.js";
import { errorPage, notFoundPage } from "./messages.js";

const pages = { list: listPage, post: postPage, settings: settingsPage, kept: keptPage, notfound: notFoundPage };
const kind = Object.keys(pages).find((name) => document.body.classList.contains(name));
(pages[kind] || errorPage)();
