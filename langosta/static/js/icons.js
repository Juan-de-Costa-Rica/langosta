// The little pictures on the layout buttons.

function drawing(shapes) {
  const namespace = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(namespace, "svg");
  for (const [name, value] of Object.entries({ viewBox: "0 0 28 18", width: "28", height: "18" })) svg.setAttribute(name, value);
  const frame = ["rect", { x: 0.75, y: 0.75, width: 26.5, height: 16.5, rx: 2.5, fill: "none", stroke: "currentColor", "stroke-width": 1.5 }];
  for (const [tag, attrs] of [frame, ...shapes]) {
    const shape = document.createElementNS(namespace, tag);
    for (const [name, value] of Object.entries(attrs)) shape.setAttribute(name, value);
    svg.append(shape);
  }
  return svg;
}

const filled = (width, height) => ["rect", { x: 1, y: 1, width, height, rx: 2, fill: "currentColor", opacity: 0.85 }];
const line = (x1, y, x2) => ["line", { x1, y1: y, x2, y2: y, stroke: "currentColor", "stroke-width": 1.5, "stroke-linecap": "round" }];

/** The source on the left, the comments on the right. */
export function sideIcon() {
  return drawing([filled(13, 16), line(17, 5, 25), line(17, 9, 25), line(17, 13, 22)]);
}

/** The source on top, the comments below. */
export function stackIcon() {
  return drawing([filled(26, 7), line(4, 11, 24), line(4, 14.5, 18)]);
}
