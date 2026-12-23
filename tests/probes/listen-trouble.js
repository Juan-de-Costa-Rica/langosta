// One piece fails while an earlier one plays: the voice goes on, and another article takes over at one click.

import { appModule, report, until } from "./common.js";

async function check() {
  const { player, toggle } = await appModule("./listen.js");
  const play = await until(() => document.querySelector(".ls-play"), 100);
  if (!play) return "no bar";
  const send = window.fetch;
  let failures = 0;
  window.fetch = (path, options) => {
    if (String(path).endsWith("/speech/1.mp3") && !failures++) return Promise.reject(new Error("made to fail"));
    return send(path, options);
  };
  play.click();
  if (!await until(() => player.state?.i >= 2 && player.state.name === "playing", 150)) return `stopped at ${player.state?.name}:${player.state?.i}`;
  if (!failures) return "nothing failed";
  const { audio } = player.state;
  toggle("bridge2");
  return player.state?.pid === "bridge2" && player.state.audio === audio ? "ok" : `still on ${player.state?.pid}`;
}

check().then(report, (error) => report(String(error)));
