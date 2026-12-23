// The entry point: draws the page the body class names.

import { listPage } from "./list.js";
import { postPage } from "./post-page.js";
import { settingsPage } from "./settings.js";
import { countSteps } from "./way-back.js";
import { errorPage, notFoundPage } from "./messages.js";

const pages = { list: listPage, post: postPage, settings: settingsPage, notfound: notFoundPage };
const kind = Object.keys(pages).find((name) => document.body.classList.contains(name));
countSteps(kind === "list");
(pages[kind] || errorPage)();
