// What the probes share: the app's module path, waiting, and the report in <body data-probe>.

const base = document.querySelector('script[src$="js/main.js"]').src;

/** Import one of the app's modules, as the page loaded it. */
export const appModule = (name) => import(new URL(name, base).href);

export const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export async function until(find, tries = 50) {
  for (let i = 0; i < tries && !find(); i++) await wait(100);
  return find();
}

export const report = (said) => { document.body.dataset.probe = said; };
