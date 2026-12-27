// The motor of the false painting (owner, 27 Dec: "a whirring motor noise (like a blind rising and falling) on the device
// where the transition is shown"; docs/SOUND.md). The renderer says when the picture before a scene begins to move
// (session.panel), room_service passes it on when it should be heard (`sound.panel`), and this plays it in time with the
// video's own frames. The sound device is opened while a scene loads and shut soon after the art is back, so nothing holds
// it while art is up. Under the page's own mute (pageMute.ts).
import { useEffect } from "react";

import type { DisplayController } from "./control/DisplayController";
import type { PanelCue } from "./control/protocol";
import { pageMuted } from "./pageMute";

const WAIT_MS = 6000; // a cue whose frame hasn't come by then is dropped
const LEAST_S = 0.3; // too little of the move left to be worth a sound
const IDLE_MS = 20000; // the device is let go this long after it was last wanted
const FADE_S = 0.08;

class Motor {
  private ctx: AudioContext | null = null;
  private now: { src: AudioBufferSourceNode; gain: GainNode } | null = null;
  private idle: number | null = null;
  private turn = 0;

  constructor(
    private readonly base: string,
    private readonly ctl: DisplayController,
  ) {}

  /** Open the sound device ahead of a move: a TV can take a moment to start hearing one. */
  open(): AudioContext {
    if (!this.ctx) this.ctx = new AudioContext();
    if (this.ctx.state === "suspended") void this.ctx.resume().catch(() => undefined);
    if (this.idle !== null) window.clearTimeout(this.idle);
    this.idle = window.setTimeout(() => this.rest(), IDLE_MS);
    return this.ctx;
  }

  /** Let the device go, but not while a scene is live: the picture comes back with no warning, and it should be heard from its start. */
  private rest(): void {
    if (this.ctl.store.getState().live) this.open();
    else this.close();
  }

  async play(cue: PanelCue): Promise<void> {
    const turn = ++this.turn;
    const until = performance.now() + WAIT_MS;
    const ctx = this.open();
    const res = await fetch(`${this.base}${cue.path}`);
    if (!res.ok) return;
    const buf = await ctx.decodeAudioData(await res.arrayBuffer());
    let at: number | null = null; // performance.now() when the move's first frame is on the screen
    while ((at = this.ctl.shownAt(cue.session, cue.pts)) === null) {
      if (turn !== this.turn || performance.now() > until) return;
      await new Promise((r) => window.setTimeout(r, 30));
    }
    // not allowed to sound (a browser nobody has clicked), muted, or overtaken by the next move
    if (turn !== this.turn || ctx !== this.ctx || ctx.state !== "running" || pageMuted()) return;
    const wait = (at - performance.now()) / 1000 - (ctx.outputLatency || ctx.baseLatency || 0);
    const late = Math.max(0, -wait);
    if (buf.duration - late < LEAST_S) return;
    this.stop();
    const src = new AudioBufferSourceNode(ctx, { buffer: buf });
    const gain = new GainNode(ctx, { gain: Math.max(0, Math.min(1, cue.volume / 100)) });
    src.connect(gain).connect(ctx.destination);
    src.start(ctx.currentTime + Math.max(0, wait), late);
    this.now = { src, gain };
    src.onended = () => {
      if (this.now?.src === src) this.now = null;
    };
    this.ctl.event("panel-sound", { way: cue.way, late_ms: Math.round(late * 1000), latency_ms: Math.round(1000 * (ctx.outputLatency || 0)) });
  }

  stop(): void {
    const n = this.now;
    this.now = null;
    if (!n || !this.ctx) return;
    const t = this.ctx.currentTime;
    n.gain.gain.setTargetAtTime(0, t, FADE_S / 3);
    n.src.stop(t + FADE_S);
  }

  close(): void {
    this.turn++;
    if (this.idle !== null) window.clearTimeout(this.idle);
    this.idle = null;
    this.now = null;
    const c = this.ctx;
    this.ctx = null;
    if (c) void c.close().catch(() => undefined);
  }
}

/** ``roomBase``: room_service's control base (ws:// or wss://…/rs), as the page connects to it. */
export function PanelSound({ ctl, roomBase }: { ctl: DisplayController | null; roomBase: string }) {
  useEffect(() => {
    if (!ctl || !roomBase || typeof AudioContext === "undefined") return;
    const m = new Motor(roomBase.replace(/^ws/i, "http").replace(/\/+$/, ""), ctl);
    const offLoading = ctl.onArtLoading((l) => l && m.open());
    const offCue = ctl.onPanel((cue) => void m.play(cue).catch((e) => ctl.event("panel-sound-failed", { error: String(e) })));
    return () => {
      offLoading();
      offCue();
      m.close();
    };
  }, [ctl, roomBase]);
  return null;
}
