import { read, saved } from "./api.js";

/** The saved copy shows at once; the server's answer replaces it. */
export function useRead(path) {
  const copy = saved(path);
  let data = $state.raw(copy?.data ?? null);
  let note = $state("");

  async function reload() {
    note = "Loading…";
    try {
      data = await read(path);
      note = "";
    } catch (error) {
      const old = saved(path);
      note = `Not updated: ${error.message}.${old ? ` Showing data from ${new Date(old.at).toLocaleString()}.` : ""}`;
    }
  }
  reload();

  return {
    get data() { return data; },
    get note() { return note; },
    reload,
  };
}
