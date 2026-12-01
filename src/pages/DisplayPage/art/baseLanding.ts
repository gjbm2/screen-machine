// Holds a picture's own overlay (the prompt caption the publisher sends with it) until that picture is on glass.
//
// The publisher sends the caption the moment the file lands on disk, but the page finds the file by polling (1 s) and
// then decodes and cross-fades it in, so the caption used to pop up over the old picture. Now the controlled page
// tells this when a base change starts and when it has landed (cross-fade done); a caption waits for that:
//   * a change already in flight: shown when it lands;
//   * one landed moments ago (the poll beat the caption): shown at once;
//   * none yet: wait GRACE_MS for one to start (the poll's lag), else show it anyway (a re-publish of the same file
//     changes nothing on glass). Never held past MAX_WAIT_MS: degrade, never refuse.

export const GRACE_MS = 3000;
export const MAX_WAIT_MS = 8000;
export const RECENT_MS = 2000;
/** A caption that names its picture waits for it this long at most: a change with a transition (~15 s) lands after. */
export const KEYED_MAX_MS = 25000;

interface Waiter {
  show: () => void;
  timer: ReturnType<typeof setTimeout> | null;
  /** The picture it belongs to (its path), when the publisher named it: shown only once that one has landed. */
  key?: string | null;
}

/** A picture's address as a path, so a caption's `base` and the page's src compare (origin and ?query dropped). */
export function baseKey(src: string | null | undefined): string | null {
  if (!src) return null;
  try {
    return new URL(src, "http://x").pathname;
  } catch {
    return src.split("?")[0];
  }
}

export class BaseLanding {
  private busy = false;
  private landedAt = Number.NEGATIVE_INFINITY;
  private landedKey: string | null = null;
  private waiting: Waiter[] = [];
  private now: () => number;

  constructor(now: () => number = () => performance.now()) {
    this.now = now;
  }

  /** A base change has started (the new picture is decoding or fading in). */
  started(): void {
    this.busy = true;
    for (const w of this.waiting) this.arm(w, w.key ? KEYED_MAX_MS : MAX_WAIT_MS);
  }

  /** The new picture is fully on glass (`src`: which one, when known). */
  landed(src?: string | null): void {
    this.busy = false;
    this.landedAt = this.now();
    this.landedKey = baseKey(src);
    this.flush();
  }

  /** Run `show` once the base it belongs to is on glass. With `base` (the picture the publisher named): only once
   *  that one has landed, so a second change close behind can't take this caption (1 Dec). */
  whenLanded(show: () => void, base?: string | null): void {
    const key = baseKey(base);
    if (key) {
      if (!this.busy && this.landedKey === key) {
        show();
        return;
      }
      const keyed: Waiter = { show, timer: null, key };
      this.waiting.push(keyed);
      this.arm(keyed, KEYED_MAX_MS);
      return;
    }
    if (!this.busy && this.now() - this.landedAt < RECENT_MS) {
      show();
      return;
    }
    const w: Waiter = { show, timer: null };
    this.waiting.push(w);
    this.arm(w, this.busy ? MAX_WAIT_MS : GRACE_MS);
  }

  dispose(): void {
    for (const w of this.waiting) if (w.timer) clearTimeout(w.timer);
    this.waiting = [];
  }

  private arm(w: Waiter, ms: number): void {
    if (w.timer) clearTimeout(w.timer);
    // a caption that names its picture is dropped if that picture never lands (another change overtook it): shown
    // late it would sit on the wrong picture (1 Dec); an unnamed one is shown, as before
    w.timer = setTimeout(() => (w.key ? this.drop(w) : this.release(w)), ms);
  }

  private drop(w: Waiter): void {
    const i = this.waiting.indexOf(w);
    if (i >= 0) this.waiting.splice(i, 1);
    if (w.timer) clearTimeout(w.timer);
  }

  private release(w: Waiter): void {
    const i = this.waiting.indexOf(w);
    if (i < 0) return;
    this.waiting.splice(i, 1);
    if (w.timer) clearTimeout(w.timer);
    w.show();
  }

  private flush(): void {
    // a caption that names its picture goes up only with that picture; others with whatever landed
    for (const w of [...this.waiting]) if (!w.key || w.key === this.landedKey) this.release(w);
  }
}
