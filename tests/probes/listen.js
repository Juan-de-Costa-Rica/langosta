// Presses Listen once the article is drawn and records each player state. "ok" once the third piece plays.

import { appModule, report, until, wait } from "./common.js";

async function check() {
  const { player } = await appModule("./listen.js");
  const play = await until(() => document.querySelector(".ls-play"), 100);
  if (!play) return "no bar";
  play.click();
  const seen = [];
  for (let k = 0; k < 150; k++) {
    await wait(100);
    const state = player.state;
    const mark = state ? `${state.name}:${state.i}` : "none";
    if (seen[seen.length - 1] !== mark) seen.push(mark);
    const marked = document.querySelectorAll(".ls-on").length;
    const note = player.controls.find((control) => control.note)?.note.textContent;
    const said = `${seen.join(" ")} marked:${marked} note:${note} mini:${Boolean(player.mini && !player.mini.el.hidden)}`;
    // Written on every tick: the page may be read before the loop ends.
    document.body.dataset.states = said;
    if (state && state.i >= 2 && state.name === "playing" && marked) return "ok";
    if (state && state.i >= 3) break;
  }
  return document.body.dataset.states;
}

check().then(report, (error) => report(String(error)));
