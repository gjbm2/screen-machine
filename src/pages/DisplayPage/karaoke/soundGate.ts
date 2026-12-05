// A new build reloads the TV page (index.tsx). While a karaoke song or the background music sounds on this page the
// reload waits for the end of the song (owner, 28 Nov: "background playing songs ... keep stopping halfway through":
// every deploy cut the song off and started it again). KaraokeLayer says each second whether sound is playing here.

let sounding = false;
let pending: (() => void) | null = null;
let gone = false;

/** The page is on its way out (a reload has been let through): nothing new should start sounding. */
export function leaving(): boolean {
  return gone;
}

/** The reload is really happening (the fade to black has begun): from now on nothing new starts sounding. Not when
 *  the reload is let through: a controlled page that is live defers it (LIVE_V1 §2.2 rule 9), maybe for the whole
 *  evening, and the background music stayed off all that time (owner, 5 Dec: "why is no background music playing"). */
export function markLeaving(): void {
  gone = true;
}

/** KaraokeLayer, once a second: is a song (or the background music) sounding on this page now? */
export function setSounding(v: boolean): void {
  sounding = v;
  if (!v && pending) {
    const run = pending;
    pending = null;
    run();
  }
}

/** Run ``reload`` now, or at the end of the song that is sounding here. */
export function reloadWhenQuiet(reload: () => void): void {
  if (!sounding) reload();
  else pending = reload;
}
