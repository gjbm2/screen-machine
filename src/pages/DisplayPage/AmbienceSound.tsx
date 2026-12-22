// The room's ambient sound on this page (owner, 21 Dec: the fire's sound through "the existing general purpose
// mechanism"; docs/SOUND.md). When the room's ambience.fire row plays on "screen:<this screen>", room_service tells
// this page (`sound.ambience`, or the welcome) to play its live fire WAV, which follows this screen's fire. Under the
// page's own mute (pageMute.ts). A browser lets a page make sound only once it has been clicked (or the site is allowed
// to autoplay): until then the first click or key anywhere on the page starts it. A stream that drops (room_service
// restarted) is opened again after a few seconds while the room still wants it.
import { useEffect } from "react";

import type { DisplayController } from "./control/DisplayController";
import { onPageMute, pageMuted } from "./pageMute";

const FADE_MS = 1500;
const RETRY_MS = 3000;

class Player {
  private audio: HTMLAudioElement | null = null;
  private want: string | null = null; // the URL wanted, or null
  private retry: number | null = null;
  private ramp: number | null = null;
  private armed = false;

  constructor(private readonly base: string) {}

  set(path: string | null): void {
    const url = path ? `${this.base}${path}` : null;
    if (url === this.want) return;
    this.want = url;
    if (url) this.open(url);
    else this.close();
  }

  muted(m: boolean): void {
    if (this.audio) this.audio.muted = m;
  }

  dispose(): void {
    this.want = null;
    this.drop();
  }

  private open(url: string): void {
    this.drop();
    const a = new Audio();
    a.preload = "auto";
    a.muted = pageMuted();
    a.volume = 0;
    a.src = `${url}${url.includes("?") ? "&" : "?"}t=${Date.now()}`; // a fresh stream, never a cached one
    const again = () => {
      if (this.audio !== a || this.want !== url) return;
      this.drop();
      this.retry = window.setTimeout(() => this.want === url && this.open(url), RETRY_MS);
    };
    a.addEventListener("error", again);
    a.addEventListener("ended", again);
    this.audio = a;
    this.start(a);
  }

  private start(a: HTMLAudioElement): void {
    a.play().then(
      () => this.fade(a, 1),
      () => this.armClick(), // not allowed yet: the first click or key starts it
    );
  }

  private armClick(): void {
    if (this.armed) return;
    this.armed = true;
    const go = () => {
      window.removeEventListener("pointerdown", go, true);
      window.removeEventListener("keydown", go, true);
      this.armed = false;
      if (this.audio && this.want) this.start(this.audio);
    };
    window.addEventListener("pointerdown", go, true);
    window.addEventListener("keydown", go, true);
  }

  private fade(a: HTMLAudioElement, to: number, then?: () => void): void {
    if (this.ramp !== null) window.clearInterval(this.ramp);
    const from = a.volume;
    const t0 = performance.now();
    this.ramp = window.setInterval(() => {
      const k = Math.min(1, (performance.now() - t0) / FADE_MS);
      a.volume = from + (to - from) * k;
      if (k >= 1) {
        if (this.ramp !== null) window.clearInterval(this.ramp);
        this.ramp = null;
        then?.();
      }
    }, 50);
  }

  private close(): void {
    const a = this.audio;
    if (!a) return;
    this.fade(a, 0, () => {
      if (this.audio === a) this.drop();
    });
  }

  private drop(): void {
    if (this.retry !== null) window.clearTimeout(this.retry);
    this.retry = null;
    if (this.ramp !== null) window.clearInterval(this.ramp);
    this.ramp = null;
    const a = this.audio;
    this.audio = null;
    if (a) {
      a.pause();
      a.removeAttribute("src"); // closes the stream: room_service stops making it
      a.load();
    }
  }
}

/** Plays the room's ambient sound on this page while room_service says so and the page is live. ``roomBase``: room_service's control
 *  base (ws:// or wss://…/rs), as the page connects to it. */
export function AmbienceSound({ ctl, roomBase }: { ctl: DisplayController | null; roomBase: string }) {
  useEffect(() => {
    if (!ctl || !roomBase) return;
    const p = new Player(roomBase.replace(/^ws/i, "http").replace(/\/+$/, ""));
    // only while this screen is live (owner, 22 Dec: "devtest should only play sound if the live mode is ON")
    let want: string | null = null;
    const apply = () => p.set(want && ctl.store.getState().live ? want : null);
    const offAmb = ctl.onAmbience((a) => {
      want = a.play && a.path ? a.path : null;
      apply();
    });
    const offLive = ctl.store.subscribe(apply);
    const offMute = onPageMute(() => p.muted(pageMuted()));
    return () => {
      offAmb();
      offLive();
      offMute();
      p.dispose();
    };
  }, [ctl, roomBase]);
  return null;
}
