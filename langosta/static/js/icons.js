// The little pictures: the signs on buttons, the two layouts, the cog of Settings, and the lobster that acts on its tiles.

export function drawing(width, height, shapes, corner = "0 0") {
  const namespace = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(namespace, "svg");
  for (const [name, value] of Object.entries({ viewBox: `${corner} ${width} ${height}`, width, height })) svg.setAttribute(name, value);
  for (const [tag, attrs] of shapes) {
    const shape = document.createElementNS(namespace, tag);
    for (const [name, value] of Object.entries(attrs)) shape.setAttribute(name, value);
    svg.append(shape);
  }
  return svg;
}

const pen = { fill: "none", stroke: "currentColor", "stroke-width": 1.6, "stroke-linecap": "round", "stroke-linejoin": "round" };
const bar = (x) => ["rect", { x, y: 3, width: 3, height: 10, rx: 0.9, fill: "currentColor" }];
// Drawn here, because a symbol the font lacks looks different on every phone and computer.
const SIGNS = {
  close: [["path", { d: "M4.2 4.2l7.6 7.6M11.8 4.2l-7.6 7.6", ...pen }]],
  check: [["path", { d: "M3.4 8.6l3.1 3 6.1-7", ...pen, "stroke-width": 1.9 }]],
  play: [["path", { d: "M5 3.4v9.2a.7.7 0 0 0 1.07.6l7.2-4.6a.7.7 0 0 0 0-1.2l-7.2-4.6A.7.7 0 0 0 5 3.4z", fill: "currentColor" }]],
  pause: [bar(3.6), bar(9.4)],
  expand: [["path", { d: "M9.6 3H13v3.4M13 3L9.2 6.8M6.4 13H3V9.6M3 13l3.8-3.8", ...pen }]],
  down: [["path", { d: "M4 6.2l4 4 4-4", ...pen }]],
  keep: [["path", { d: "M4.6 2.6h6.8c.5 0 .9.4.9.9v10L8 10.6l-4.3 2.9v-10c0-.5.4-.9.9-.9z", ...pen }]],
  find: [["path", { d: "M8 13V6M4.8 9L8 5.8 11.2 9M4 2.8h8", ...pen }]],
};

/** A sign as tall as a line's letters, in the color of the words beside it: "close", "check", "play", "pause", "expand", "down", "keep" or "find". */
export function sign(name) {
  const svg = drawing(16, 16, SIGNS[name]);
  svg.setAttribute("class", `sign sign-${name}`);
  svg.setAttribute("aria-hidden", "true");
  return svg;
}

const frame = ["rect", { x: 0.75, y: 0.75, width: 26.5, height: 16.5, rx: 2.5, fill: "none", stroke: "currentColor", "stroke-width": 1.5 }];
const filled = (width, height) => ["rect", { x: 1, y: 1, width, height, rx: 2, fill: "currentColor", opacity: 0.85 }];
const line = (x1, y, x2) => ["line", { x1, y1: y, x2, y2: y, stroke: "currentColor", "stroke-width": 1.5, "stroke-linecap": "round" }];

/** The source on the left, the comments on the right. */
export function sideIcon() {
  return drawing(28, 18, [frame, filled(13, 16), line(17, 5, 25), line(17, 9, 25), line(17, 13, 22)]);
}

/** The source on top, the comments below. */
export function stackIcon() {
  return drawing(28, 18, [frame, filled(26, 7), line(4, 11, 24), line(4, 14.5, 18)]);
}

/** A cog with eight soft teeth: a circle whose radius swings eight times on its way round. */
export function cogIcon() {
  const points = Array.from({ length: 160 }, (_, i) => {
    const turn = (2 * Math.PI * i) / 160;
    const radius = 8.4 + 1.28 * Math.tanh(2.2 * Math.cos(8 * turn));
    return `${(12 + radius * Math.sin(turn)).toFixed(2)} ${(12 - radius * Math.cos(turn)).toFixed(2)}`;
  });
  return drawing(24, 24, [["path", { d: `M${points.join("L")}Z`, ...pen }], ["circle", { cx: 12, cy: 12, r: 2.9, ...pen }]]);
}

/** The lobster of the masthead with eyes, open and shut, claws that move, and sunglasses. */
export function livelyLobster() {
  const red = (d, name) => ["path", { d, fill: "#e04a30", ...(name && { class: name }) }];
  const dot = (cx, r, fill, name) => ["circle", { cx, cy: 19, r, fill, class: name }];
  return drawing(49, 61, [
    red("M29 14C24 6 16 3 8 2C16 5 22 9 26 15ZM35 14C40 6 48 3 56 2C48 5 42 9 38 15Z"),
    red("M24 22C18 22 12 18 10 11C9 7 11 4 14 5C13 8 14 11 17 12C16 9 17 6 20 6C21 11 23 15 26 18Z", "left-claw"),
    red("M40 22C46 22 52 18 54 11C55 7 53 4 50 5C51 8 50 11 47 12C48 9 47 6 44 6C43 11 41 15 38 18Z", "right-claw"),
    red("M32 14A8 11 0 0 1 32 36A8 11 0 0 1 32 14ZM28 35H36A2.5 2.5 0 0 1 36 40H28A2.5 2.5 0 0 1 28 35ZM29 41H35A2.5 2.5 0 0 1 35 46H29A2.5 2.5 0 0 1 29 41ZM29.7 47H34.3A2.2 2.2 0 0 1 34.3 51.5H29.7A2.2 2.2 0 0 1 29.7 47Z"),
    red("M32 51L23 61C27 62 30 61 32 58C34 61 37 62 41 61Z"),
    red("M24.5 27L17 30L17.5 31.5L25 29ZM24.5 31L18 35L19 36.3L25.3 33ZM39.5 27L47 30L46.5 31.5L39 29ZM39.5 31L46 35L45 36.3L38.7 33Z"),
    dot(27.3, 4.6, "#fff", "eye"), dot(36.7, 4.6, "#fff", "eye"), dot(27.6, 2.5, "#1c1c1e", "eye"), dot(36.4, 2.5, "#1c1c1e", "eye"),
    dot(27.3, 4.6, "#f6a08d", "shut"), dot(36.7, 4.6, "#f6a08d", "shut"),
    ["path", { d: "M24 19.5Q27.3 23.5 30.6 19.5M33.4 19.5Q36.7 23.5 40 19.5", fill: "none", stroke: "#1c1c1e", "stroke-width": 2, "stroke-linecap": "round", class: "shut" }],
    ["path", { d: "M18.5 13.5H45.5V16.5C45.5 22.5 43 25.5 38.8 25.5C35.2 25.5 33.4 22.5 33 18.5H31C30.6 22.5 28.8 25.5 25.2 25.5C21 25.5 18.5 22.5 18.5 16.5Z", fill: "#1c1c1e", stroke: "#fff", "stroke-width": 1, "stroke-linejoin": "round", class: "shades" }],
    ["path", { d: "M22.6 20L24.8 17M36.4 20L38.6 17", fill: "none", stroke: "#fff", "stroke-width": 1.4, "stroke-linecap": "round", class: "shades glint" }],
  ], "7.5 1.5");
}

/** A picture on a tiny post: a sky, a sun, a hill. */
export function tinyPicture() {
  return drawing(22, 19, [["rect", { width: 22, height: 19, rx: 4, class: "sky" }], ["circle", { cx: 15.5, cy: 6, r: 2.5, fill: "#fff", opacity: .85 }],
    ["path", { d: "M0 15L7 8L13 14L16 11L22 16A4 4 0 0 1 18 19H4A4 4 0 0 1 0 15Z", class: "hill" }]]);
}
