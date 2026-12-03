/* Requests go through the Android shell, which holds the server key. The last
   answer of each read is kept so the screens still open without a connection. */

const waiting = new Map();
let next = 0;

window.onApi = ({ id, status, body }) => {
  waiting.get(id)?.({ status, body });
  waiting.delete(id);
};

function request(start) {
  return new Promise((resolve, reject) => {
    const id = String(++next);
    waiting.set(id, ({ status, body: text }) => {
      if (status === 200) return resolve(JSON.parse(text));
      const error = new Error(status ? `server answered ${status}` : "cannot reach the server; is Tailscale on?");
      error.status = status;
      if (!status) error.message = text || error.message;
      reject(error);
    });
    start(id);
  });
}

const call = (method, path, body = "") => request((id) => window.shell.api(id, method, path, body));

export function saved(path) {
  try {
    return JSON.parse(localStorage.getItem(path));
  } catch {
    return null;
  }
}

export async function read(path) {
  const data = await call("GET", path);
  try {
    localStorage.setItem(path, JSON.stringify({ data, at: new Date().toISOString() }));
  } catch {
    /* a full store only loses the offline copy */
  }
  return data;
}

export const connect = (address, key) => request((id) => window.shell.connect(id, address, key));

/** Forgets the server and the saved copies of what it sent. */
export function disconnect() {
  window.shell.disconnect();
  try {
    for (const name of Object.keys(localStorage)) if (name.startsWith("/")) localStorage.removeItem(name);
    sessionStorage.clear();
  } catch {
    /* nothing was saved */
  }
}

export const upload = (name) => request((id) => window.shell.upload(id, name));
export const get = (path) => call("GET", path);
export const post = (path, body = {}) => call("POST", path, JSON.stringify(body));

export const mark = (id, status) => call("POST", `/mistakes/${id}`, JSON.stringify({ status }));
