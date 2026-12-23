// What the probes share: the app's module path, waiting, and the report in <body data-probe>.

const base = document.querySelector('script[src$="js/main.js"]').src;

/** Import one of the app's modules, as the page loaded it. */
export const appModule = (name) => import(new URL(name, base).href);

export const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export async function until(find, tries = 50) {
  for (let i = 0; i < tries && !find(); i++) await wait(100);
  return find();
}

/** The addresses that videos matching `selector` get from now on. The test's files are no real videos, so a player soon gives up and clears its own. */
export function videoAddresses(selector) {
  const seen = [];
  new MutationObserver((changes) => { for (const { target } of changes) if (target.matches(selector) && target.src) seen.push(target.src); })
    .observe(document.body, { subtree: true, attributeFilter: ["src"] });
  return seen;
}

export const report = (said) => { document.body.dataset.probe = said; };
