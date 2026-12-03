/* Which side is being practised: shared by chat, progress and mistakes. */
export const TRACKS = ["english", "interview"];

export function storedTrack() {
  try {
    return TRACKS.includes(localStorage.getItem("track")) ? localStorage.getItem("track") : TRACKS[0];
  } catch {
    return TRACKS[0];
  }
}

export function storeTrack(track) {
  try {
    localStorage.setItem("track", track);
  } catch {
    /* it then lasts until the app closes */
  }
}
