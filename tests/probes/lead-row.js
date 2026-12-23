// On a narrow screen a top story keeps its media button and its skip mark beside the title.

import { report, until } from "./common.js";

const row = await until(() => document.querySelector(".row.big:has(.th.none)"));
const box = (name) => row.querySelector(name).getBoundingClientRect();
const beside = (name) => box(name).left >= box(".row-link").right && box(name).bottom <= box(".row-link").bottom + 1;
report(!row ? "no top story with a media button" : [".th", ".skip"].filter((name) => !beside(name)).map((name) => name + " is not beside the title").join(", ") || "ok");
