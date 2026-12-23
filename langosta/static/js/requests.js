// Talking to the server.

/** The server's JSON answer to `body`; {error} when it cannot be reached. */
export async function post(path, body) {
  try {
    const response = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    return await response.json();
  } catch {
    return { error: "The server did not answer. Try again.", unreachable: true };
  }
}

/** The JSON at `path`, or null when it cannot be had. */
export async function getJson(path) {
  try {
    const response = await fetch(path);
    return response.ok ? await response.json() : null;
  } catch {
    return null;
  }
}
