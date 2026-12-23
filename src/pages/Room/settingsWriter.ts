// Sends one scene's settings to the room as a finger moves them: one request at a time, at most one per 200 ms, and
// the last value always goes. `held` is what the finger set and the room hasn't yet shown, so the page never jumps
// back mid-drag; a refusal lets go of it. No React: useSceneSettings.ts drives it.

import { valuesEqual } from "./catalog.ts";
import type { Params } from "./types";

export type SettingsBody = { set: Params } | { reset: true };

const GAP_MS = 200;
/** A value the room took but never showed (it kept another) is let go after this long. */
const HOLD_MS = 4000;

export class SettingsWriter {
  held: Params = {};
  /** The last refusal; the next change clears it. */
  error: unknown = null;
  /** Something has been taken since the last refusal. */
  taken = false;
  private queue: Params = {};
  private resetting = false;
  private inFlight = false;
  private lastAt = -Infinity;
  private timer: ReturnType<typeof setTimeout> | null = null;
  private rest: ReturnType<typeof setTimeout> | null = null;
  private closed = false;
  private readonly send: (body: SettingsBody) => Promise<unknown>;
  private readonly changed: () => void;

  constructor(send: (body: SettingsBody) => Promise<unknown>, changed: () => void) {
    this.send = send;
    this.changed = changed;
  }

  get busy(): boolean {
    return this.inFlight || this.waiting;
  }

  private get waiting(): boolean {
    return this.resetting || Object.keys(this.queue).length > 0;
  }

  change(name: string, value: unknown) {
    this.held = { ...this.held, [name]: value };
    this.put(name, value);
  }

  /** One press of a button: sent once, never held. */
  press(name: string) {
    this.put(name, true);
  }

  /** Back to the scene's own values. */
  reset(defaults: Params) {
    this.queue = {};
    this.resetting = true;
    this.held = { ...defaults };
    this.begin();
  }

  /** Let go of what the room now shows itself. */
  settle(stored: Params, defaults: Params) {
    if (this.busy) return;
    const left = Object.entries(this.held).filter(([k, v]) => !valuesEqual(k in stored ? stored[k] : defaults[k], v));
    if (left.length === Object.keys(this.held).length) return;
    this.held = Object.fromEntries(left);
    this.tell();
  }

  open() {
    this.closed = false;
  }

  /** The page moved on: what is still waiting goes now. */
  close() {
    this.closed = true;
    this.stop("rest");
    if (this.timer) {
      this.stop("timer");
      void this.flush();
    }
  }

  private put(name: string, value: unknown) {
    this.queue = { ...this.queue, [name]: value };
    this.begin();
  }

  private begin() {
    this.error = null;
    this.stop("rest");
    this.plan();
    this.tell();
  }

  private plan() {
    if (this.inFlight || this.timer || !this.waiting) return;
    const wait = this.closed ? 0 : this.lastAt + GAP_MS - Date.now();
    if (wait <= 0) void this.flush();
    else
      this.timer = setTimeout(() => {
        this.timer = null;
        void this.flush();
      }, wait);
  }

  private async flush() {
    if (this.inFlight || !this.waiting) return;
    // a reset goes first; what was changed after it goes next
    const set = this.resetting ? null : this.queue;
    if (set) this.queue = {};
    else this.resetting = false;
    this.inFlight = true;
    this.lastAt = Date.now();
    try {
      await this.send(set ? { set } : { reset: true });
      this.taken = true;
    } catch (e) {
      this.error = e;
      this.taken = false;
      const gone = Object.keys(set ?? this.held).filter((k) => !(k in this.queue));
      this.held = Object.fromEntries(Object.entries(this.held).filter(([k]) => !gone.includes(k)));
    } finally {
      this.inFlight = false;
      this.plan();
      if (!this.busy && !this.closed && Object.keys(this.held).length) {
        this.stop("rest");
        this.rest = setTimeout(() => {
          this.rest = null;
          this.held = {};
          this.tell();
        }, HOLD_MS);
      }
      this.tell();
    }
  }

  private stop(which: "timer" | "rest") {
    if (this[which]) clearTimeout(this[which]);
    this[which] = null;
  }

  private tell() {
    if (!this.closed) this.changed();
  }
}
