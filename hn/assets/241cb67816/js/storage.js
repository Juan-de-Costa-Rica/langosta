// The browser's storage. Some browsers refuse it; the page then works, and forgets.

function guarded(name) {
  const attempt = (use) => {
    try { return use(window[name]); } catch { return null; }
  };
  return {
    getItem: (key) => attempt((storage) => storage.getItem(key)),
    setItem: (key, value) => attempt((storage) => storage.setItem(key, value)),
    removeItem: (key) => attempt((storage) => storage.removeItem(key)),
  };
}

export const local = guarded("localStorage");
export const session = guarded("sessionStorage");
