// The small line under "You’ve reached the end of Reddit.", another one each day.

const LINES = [
  "Go outside. The paper will be here tomorrow.",
  "The tide is out. So are you.",
  "That was the whole paper. There is no second page.",
  "Somebody near you would like a phone call.",
  "The rest of the internet can wait.",
  "A good time to put the kettle on.",
  "Read a book. They end too.",
  "Your coffee is probably cold by now.",
  "Look out of the window for a minute. No ads there either.",
  "The sea is still there. It always is.",
  "You missed a lot of posts. None of them will matter tomorrow.",
  "You can close this tab. It won't mind.",
  "Fold the paper, feed the cat.",
  "Most of today is still unused.",
  "Drink some water. Lobsters swear by it.",
  "Done. That is a nice word.",
];

const dayOf = (day) => (day ? new Date(day + "T12:00:00") : new Date());

/** The line of a day, given as "2026-12-24"; of today without one. */
export function lastLine(day) {
  const date = dayOf(day);
  return LINES[Math.floor(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()) / 86400e3) % LINES.length];
}

/** Once a week the paper asks for something back, and only of who has read it all. */
export const isAskingDay = (day) => dayOf(day).getDay() === 0;
