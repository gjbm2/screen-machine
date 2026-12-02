// The karaoke screens' prompts for the singers (owner, 27 Nov), drawn by KaraokeLayer:
// - JoinCard: a QR code that opens the karaoke panel (/karaoke) on a phone. Large while karaoke rests (the room in a
//   karaoke mode, nothing playing: every screen), small in a corner while a song plays with nothing queued after it.
//   The address is the server's (routes/karaoke/join.py: the machine's LAN address when .env says localhost).
// - NextUp: towards the end of a song, who and what is next, so the next singer gets ready. Gentle: one banner that
//   fades in NEXT_UP_S before the end and stays, no ticking count (owner: "we don't want to be TOO aggressive about
//   countdowns, just enough to get the next person ready to roll"); a thin bar along its foot drains over the last
//   NEXT_UP_S, and as a song starts it says how long until the next singer is on (owner, 27 Nov: "a countdown bar
//   probably so next singer knows how long they have"). One place, top right, two sizes (owner, 2 Dec): a smaller
//   reminder ("in 3:12") as a song starts and for a few seconds every half minute, the full card for the last
//   NEXT_UP_S (KaraokeLayer: NEXT_AT_START_S, NEXT_EVERY_S, NEXT_REMIND_S).

//
// Drawn over the live video, so cheap to composite (KaraokeLayer.tsx's head note): solid dark cards (no backdrop
// blur: that alone cost the kiosk 7-12% of the video's frames), one hard text shadow, the bar drained by a transform.

import { memo, useLayoutEffect, useRef, type CSSProperties } from "react";
import { QRCodeSVG } from "qrcode.react";
import { CARD_TEXT } from "./fx";

export const NEXT_UP_S = 30; // the next-up banner, this long before the song's end
export const NEXT_SMALL = 0.7; // the up-next reminder's size, against the full card of the last NEXT_UP_S
export const LOW_FROM_S = 20; // the small join code, from this far into a song with nothing after it

const FONT = "'Segoe UI', 'Helvetica Neue', Arial, sans-serif";
const textStyle: CSSProperties = CARD_TEXT;
const CARD_FILL = "rgba(0,0,0,0.72)"; // was 0.55 over a backdrop blur: a touch darker without the blur

/** Names as said aloud: "Clare", "Clare & Tom", "Clare, Tom & Ann". */
export function namesText(names: string[] | undefined | null): string {
  const n = (names ?? []).filter(Boolean);
  return n.length < 2 ? (n[0] ?? "") : `${n.slice(0, -1).join(", ")} & ${n[n.length - 1]}`;
}

/** How the up-next faces call their singers (owner, 2 Dec: "have them pulse larger to draw attention to the face
 *  we're asking those people to get ready"). Each face pops in (duets one after another), then beats: a quick swell
 *  and a rest, with a gold ring spreading out from behind it; a duet's faces beat in turn, so each singer gets their
 *  own moment. "calm" while the turn is minutes off (a slow breath, a faint ring), "ready" when it is time to get up
 *  (the bar's last NEXT_UP_S, or between songs): a stronger, quicker beat. Gentle either way (no flashing, no shake).
 *  Only transform and opacity animate, so the compositor draws it over the live video without a repaint. */
export type FaceMood = "calm" | "ready";
const BEAT_S: Record<FaceMood, number> = { calm: 3.2, ready: 1.7 };
const IN_S = 0.65; // the pop-in
const IN_STAGGER_S = 0.15; // the next face in a duet lands this much later
const GOLD = "rgba(255,214,90,";
if (typeof document !== "undefined" && !document.getElementById("sm-karaoke-faces")) {
  const st = document.createElement("style");
  st.id = "sm-karaoke-faces";
  st.textContent = [
    "@keyframes smkFaceIn{0%{opacity:0;transform:scale(.55)}60%{opacity:1;transform:scale(1.1)}100%{opacity:1;transform:scale(1)}}",
    "@keyframes smkBeatCalm{0%,100%{transform:scale(1)}45%{transform:scale(1.06)}}",
    "@keyframes smkBeatReady{0%,40%,100%{transform:scale(1)}14%{transform:scale(1.15)}26%{transform:scale(1.03)}}",
    "@keyframes smkRipple{0%{opacity:0;transform:scale(1)}8%{opacity:1;transform:scale(1.04)}50%{opacity:.75;transform:scale(1.38)}80%,100%{opacity:0;transform:scale(1.6)}}",
  ].join("");
  document.head.appendChild(st);
}

/** The square of a picture a round shows, as fractions of its width and height (routes/karaoke/singer_photos.crops). */
export type FaceCrop = { l: number; t: number; sw: number; sh: number };
function framed(c: FaceCrop | undefined): CSSProperties {
  if (!c || !(c.sw > 0) || !(c.sh > 0)) {
    return { display: "block", width: "100%", height: "100%", objectFit: "cover", objectPosition: "50% 25%" };
  }
  // the picture scaled so the square fills the round: sizes and offsets as percentages of the (square) round
  return {
    position: "absolute",
    display: "block",
    maxWidth: "none",
    width: `${100 / c.sw}%`,
    height: `${100 / c.sh}%`,
    left: `${(-c.l / c.sw) * 100}%`,
    top: `${(-c.t / c.sh) * 100}%`,
  };
}

/** The zoom in (owner, 2 Dec: "headshots likely more recognisable. I'm fine with a zoom effect or whatever makes it fun
 *  & charismatic"): a round lands showing the whole picture (the riff's scene), then pushes in to the singer's face.
 *  A Web Animation of the picture's transform (the compositor's), from the whole picture's square to the face's. */
const ZOOM_AFTER_S = 0.45; // after the round starts to land
const ZOOM_S = 1.7;
function FaceImg({ src, crop, zoomAt }: { src: string; crop?: FaceCrop; zoomAt: number | null }) {
  const ref = useRef<HTMLImageElement>(null);
  const key = crop ? `${crop.l},${crop.t},${crop.sw},${crop.sh}` : "";
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el || !crop || zoomAt == null || !el.animate) return;
    // the whole picture's square (as an uncropped round shows it), in the round's units (%), against the face's
    const portrait = crop.sw >= crop.sh; // side/w >= side/h: taller than wide
    const sw0 = portrait ? 1 : crop.sw / crop.sh;
    const sh0 = portrait ? crop.sh / crop.sw : 1;
    const l0 = portrait ? 0 : 0.5 * (1 - sw0);
    const t0 = portrait ? 0.25 * (1 - sh0) : 0;
    if (sw0 <= crop.sw * 1.05) return; // the face already fills the picture: nothing to push in to
    const dx = (-l0 / sw0 + crop.l / crop.sw) * 100;
    const dy = (-t0 / sh0 + crop.t / crop.sh) * 100;
    const from = `translate(${dx * crop.sw}%, ${dy * crop.sh}%) scale(${crop.sw / sw0})`;
    const a = el.animate([{ transform: from }, { transform: "none" }], {
      duration: ZOOM_S * 1000,
      delay: zoomAt * 1000,
      easing: "cubic-bezier(.45,0,.2,1)",
      fill: "backwards",
    });
    return () => a.cancel();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [src, key, zoomAt == null]);
  return <img ref={ref} src={src} alt="" style={{ ...framed(crop), transformOrigin: "0 0" }} />;
}

/** The photos as overlapping rounds, ``size`` across (a CSS length); with a ``mood``, they come alive (FaceMood). */
export function Faces({
  photos,
  size,
  mood,
  crops,
}: {
  photos: string[];
  size: string;
  mood?: FaceMood;
  /** Each picture's face square (/karaoke/now photo_crops); without one, the picture's upper middle. */
  crops?: Record<string, FaceCrop>;
}) {
  if (!photos.length) return null;
  const shown = photos.slice(0, 4);
  const beat = mood ? BEAT_S[mood] : 0;
  const edge = `calc(${size} * 0.04)`;
  return (
    <span style={{ display: "inline-flex", flexShrink: 0, verticalAlign: "middle" }}>
      {shown.map((u, i) => {
        // the beat starts once every face has landed; a duet's faces share the beat out between them
        const beatAt = (shown.length - 1) * IN_STAGGER_S + IN_S + (i * beat) / shown.length;
        return (
          <span
            key={u}
            data-sm-face=""
            style={{
              position: "relative",
              display: "inline-block",
              width: size,
              height: size,
              flexShrink: 0,
              marginLeft: i ? `calc(${size} * -0.28)` : 0,
              zIndex: shown.length - i,
              ...(mood ? { animation: `smkFaceIn ${IN_S}s cubic-bezier(.3,1.4,.5,1) ${i * IN_STAGGER_S}s both` } : {}),
            }}
          >
            {mood && (
              <span
                style={{
                  position: "absolute",
                  inset: 0,
                  borderRadius: "50%",
                  border: `calc(${size} * 0.07) solid ${GOLD}${mood === "ready" ? 1 : 0.8})`,
                  opacity: 0,
                  willChange: "transform, opacity",
                  animation: `smkRipple ${beat}s ease-out ${beatAt}s infinite`,
                }}
              />
            )}
            {/* the round (it beats), the picture inside it framed on the face (crops) */}
            <span
              style={{
                position: "relative",
                display: "block",
                width: "100%",
                height: "100%",
                boxSizing: "border-box",
                borderRadius: "50%",
                overflow: "hidden",
                background: "#222",
                border: `${edge} solid rgba(255,255,255,0.9)`,
                boxShadow: "0 0.1em 0.4em rgba(0,0,0,0.6)",
                ...(mood
                  ? {
                      willChange: "transform",
                      animation: `${mood === "ready" ? "smkBeatReady" : "smkBeatCalm"} ${beat}s ease-in-out ${beatAt}s infinite`,
                    }
                  : {}),
              }}
            >
              <FaceImg src={u} crop={crops?.[u]} zoomAt={mood ? i * IN_STAGGER_S + ZOOM_AFTER_S : null} />
            </span>
          </span>
        );
      })}
    </span>
  );
}

/** The address without its scheme, for reading off the screen. */
const shortUrl = (url: string) => url.replace(/^https?:\/\//, "");

/** (memo: the layer redraws each frame while a song is up; the code itself never changes) */
export const JoinCard = memo(function JoinCard({
  url,
  small = false,
  opacity = 1,
}: {
  url: string;
  small?: boolean;
  opacity?: number;
}) {
  const qr = small ? "13vh" : "26vh";
  return (
    <div
      data-sm-karaoke-join={small ? "small" : "rest"}
      style={{
        position: "absolute",
        ...(small ? { right: "3vw", top: "4vh" } : { right: "5vw", top: "50%", transform: "translateY(-50%)" }),
        display: "flex",
        flexDirection: small ? "row" : "column",
        alignItems: "center",
        gap: small ? "1.2vw" : "2vh",
        padding: small ? "1.2vh 1.2vw" : "3vh 2.4vw",
        borderRadius: small ? "1.6vh" : "2.4vh",
        background: CARD_FILL,
        fontFamily: FONT,
        opacity,
        maxWidth: small ? "34vw" : "30vw",
      }}
    >
      <div style={{ background: "#fff", padding: small ? "0.8vh" : "1.4vh", borderRadius: "1vh", lineHeight: 0 }}>
        <QRCodeSVG value={url} level="M" style={{ width: qr, height: qr, display: "block" }} />
      </div>
      <div style={{ ...textStyle, textAlign: small ? "left" : "center" }}>
        <div style={{ fontSize: small ? "min(1.9vw, 32px)" : "min(3.2vw, 54px)", fontWeight: 800, lineHeight: 1.1 }}>
          {small ? "Nothing queued next" : "Pick a song"}
        </div>
        <div style={{ fontSize: small ? "min(1.4vw, 24px)" : "min(1.9vw, 32px)", opacity: 0.9, marginTop: "0.3em" }}>
          {small ? "Scan to add one" : "Scan with your phone's camera"}
        </div>
        {!small && (
          <div style={{ fontSize: "min(1.3vw, 22px)", opacity: 0.7, marginTop: "0.6em", wordBreak: "break-all" }}>
            {shortUrl(url)}
          </div>
        )}
      </div>
    </div>
  );
});

export function NextUp({
  title,
  artist,
  singers,
  photos = [],
  crops,
  opacity,
  left,
  inS,
}: {
  title: string;
  artist: string;
  singers?: string[];
  /** The next singers' own photos (KaraokeLayer). */
  photos?: string[];
  /** Their face squares (Faces). */
  crops?: Record<string, FaceCrop>;
  opacity: number;
  /** The bar: how much of the last NEXT_UP_S is left, 0-1; null: none. */
  left?: number | null;
  /** Seconds until the song playing ends, while that is further off than the bar's span: said as m:ss. */
  inS?: number | null;
}) {
  const singer = namesText(singers);
  const song = artist ? `${title} (${artist})` : title;
  return (
    <div
      data-sm-karaoke-next=""
      style={{
        position: "absolute",
        right: "3vw",
        top: "4vh",
        maxWidth: "46vw",
        padding: "1.4vh 1.6vw",
        borderRadius: "1.6vh",
        background: CARD_FILL,
        borderLeft: "0.5vh solid rgba(255,214,90,0.95)",
        fontFamily: FONT,
        opacity,
        // the reminder (minutes off: inS) is the same card, smaller; it grows into the full card for the last NEXT_UP_S
        transform: `translateY(${(1 - opacity) * -1.5}vh) scale(${inS != null ? NEXT_SMALL : 1})`,
        transformOrigin: "100% 0",
        transition: "transform 0.8s cubic-bezier(.3,1.2,.5,1)",
        display: "flex",
        // the reminder: the faces with the names under them, no wider than the faces (owner, 2 Dec)
        flexDirection: inS != null ? "column" : "row",
        alignItems: "center",
        gap: inS != null ? "0.8vh" : "1.4vw",
        ...(inS != null ? { borderLeft: "none", borderTop: "0.5vh solid rgba(255,214,90,0.95)", padding: "1.4vh 1.2vw 1.2vh" } : {}),
        ...textStyle,
      }}
    >
      {/* the next singers' faces big, beside the words (owner, 2 Dec: "quite a bit bigger") */}
      {photos.length > 0 && <Faces photos={photos} size={NEXT_FACE} mood={inS != null ? "calm" : "ready"} crops={crops} />}
      {/* the reminder (owner, 2 Dec: "shouldn't show song name etc. just the people's names & photos -- a smaller
          version, less wide"): the names, and when */}
      {inS != null ? (
        <div style={{ textAlign: "center", whiteSpace: "nowrap" }}>
          <div style={{ fontSize: "min(2.4vw, 40px)", fontWeight: 800, lineHeight: 1.1 }}>{singer || "Up next"}</div>
          {/* the countdown to their turn (owner, 2 Dec: "headshot, name, countdown timer") */}
          {/* a timer, read as one (owner: "countdown timer needs to be clearer"): ON IN 3:12 in a gold pill */}
          <div
            data-sm-karaoke-next-in=""
            style={{
              display: "inline-flex",
              alignItems: "baseline",
              gap: "0.45em",
              marginTop: "0.6vh",
              padding: "0.35vh 0.9vw 0.5vh",
              borderRadius: "999px",
              border: "0.3vh solid rgba(255,214,90,0.95)",
              background: "rgba(255,214,90,0.14)",
              color: "#ffd65a",
            }}
          >
            <span style={{ fontSize: "min(1.2vw, 20px)", fontWeight: 800, letterSpacing: "0.12em" }}>ON IN</span>
            <span style={{ fontSize: "min(2.8vw, 47px)", fontWeight: 900, lineHeight: 1, fontVariantNumeric: "tabular-nums" }}>
              {Math.floor(inS / 60)}:{String(Math.floor(inS % 60)).padStart(2, "0")}
            </span>
          </div>
        </div>
      ) : (
      <div style={{ minWidth: 0 }}>
      <div style={{ fontSize: "min(2.3vw, 38px)", fontWeight: 800, lineHeight: 1.15 }}>
        {singer ? `${singer}, you're up next` : "Up next"}
      </div>
      <div style={{ fontSize: "min(1.7vw, 28px)", opacity: 0.92, marginTop: "0.25em" }}>
        {singer ? `Get ready for ${song}` : song}
      </div>
      {left != null && (
        <div
          data-sm-karaoke-next-bar=""
          style={{ marginTop: "1.1vh", height: "0.6vh", borderRadius: "0.3vh", background: "rgba(255,255,255,0.22)", overflow: "hidden" }}
        >
          <div
            style={{
              height: "100%",
              width: "100%",
              borderRadius: "0.3vh",
              background: "rgba(255,214,90,0.95)",
              // drained by a transform (the compositor's), not a width (a raster each frame)
              transform: `scaleX(${Math.max(0, Math.min(1, left)).toFixed(4)})`,
              transformOrigin: "0 50%",
              willChange: "transform",
            }}
          />
        </div>
      )}
      </div>
      )}
    </div>
  );
}

/** The up-next overlays' faces, across (a CSS length): about three lines of their headline. */
export const NEXT_FACE = "min(11vh, 7vw)";

/** The handover (owner, 2 Dec: "how does this segue from next up to person singing / intro card"): in a song's last
 *  seconds the next singers' faces lift off the up-next card and glide, growing, to where their intro picture comes
 *  up (the hero card's picture side), hold there through the dark between the songs, and dissolve into the intro.
 *  Drawn at their landed size and flown in by a transform from the card's faces (the compositor's: crisp, no repaint). */
export const FLY_AT_S = 2.2; // the faces lift off this long before the song's end
const FLY_S = 1.5;
export function FlyingFaces({
  photos,
  crops,
  leaving,
  heroB,
}: {
  photos: string[];
  crops?: Record<string, FaceCrop>;
  /** The intro card is up: dissolve. */
  leaving: boolean;
  /** The intro is the hero card's layout b (the picture filling the right two thirds): land on the face's own place in
   *  it, so the picture builds out around the face (owner, 2 Dec: "why doesn't it blend into the new singer picture
   *  properly?"). */
  heroB: boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const shown = photos.slice(0, 2);
  const two = shown.length > 1;
  const vw = window.innerWidth / 100;
  const vh = window.innerHeight / 100;
  // Where each face sits in the hero picture (layout b: each picture a box at the right, height 100vh, the picture
  // covering it at 50% 25%), as a square in pixels; null where it can't be known (no crop): the centre, as before.
  const landing = shown.map((u, i) => {
    const c = crops?.[u];
    if (!heroB || !c || !(c.sw > 0) || !(c.sh > 0)) return null;
    const boxW = (two ? 33 : 66) * vw;
    const boxL = (two ? 34 + i * 33 : 34) * vw;
    const boxH = 100 * vh;
    const r = c.sw / c.sh; // the picture's height over its width
    const k = Math.max(boxW, boxH / r); // its width on the screen
    const ox = (boxW - k) * 0.5;
    const oy = (boxH - k * r) * 0.25;
    return { left: boxL + ox + c.l * k, top: oy + c.t * r * k, size: c.sw * k };
  });
  const d = two ? 56 : 74; // the fallback round, vh across
  useLayoutEffect(() => {
    const box = ref.current;
    if (!box) return;
    // from the card's own faces where they are (one layout read, once), else the card's corner
    const src = Array.from(document.querySelectorAll<HTMLElement>("[data-sm-karaoke-next] [data-sm-face]"));
    const rounds = Array.from(box.querySelectorAll<HTMLElement>("[data-sm-fly]"));
    const anims = rounds.map((el, i) => {
      const to = el.getBoundingClientRect();
      const from = src[i]?.getBoundingClientRect() ?? {
        left: window.innerWidth * 0.8,
        top: window.innerHeight * 0.06,
        width: window.innerHeight * 0.11,
        height: window.innerHeight * 0.11,
      };
      const s = from.width / Math.max(1, to.width);
      const dx = from.left + from.width / 2 - (to.left + to.width / 2);
      const dy = from.top + from.height / 2 - (to.top + to.height / 2);
      return el.animate(
        [
          { transform: `translate(${dx}px, ${dy}px) scale(${s})` },
          { transform: `translate(${dx * 0.25}px, ${dy * 0.55}px) scale(${0.55 + s * 0.2})`, offset: 0.55 },
          { transform: "none" },
        ],
        { duration: FLY_S * 1000, delay: i * 120, easing: "cubic-bezier(.5,0,.2,1)", fill: "backwards" },
      );
    });
    return () => anims.forEach((a) => a.cancel());
  }, []);
  const round = (u: string, extra: CSSProperties, edge: string) => (
    <span
      key={u}
      data-sm-fly=""
      style={{
        display: "block",
        borderRadius: "50%",
        overflow: "hidden",
        background: "#222",
        boxSizing: "border-box",
        boxShadow: "0 1vh 4vh rgba(0,0,0,0.6)",
        willChange: "transform",
        ...extra,
      }}
    >
      <img src={u} alt="" style={framed(crops?.[u])} />
      {/* the gold edge on its own layer, so it can go before the face does */}
      <span
        style={{
          position: "absolute",
          inset: 0,
          borderRadius: "50%",
          border: `${edge} solid ${GOLD}0.95)`,
          opacity: leaving ? 0 : 1,
          transition: "opacity 0.35s ease-out",
        }}
      />
    </span>
  );
  return (
    <div
      ref={ref}
      data-sm-karaoke-fly=""
      style={{
        position: "absolute",
        inset: 0,
        pointerEvents: "none",
        opacity: leaving ? 0 : 1,
        // landed on its own place in the picture: the picture is already there under it, so it melts away slowly
        transition: `opacity ${landing.some(Boolean) ? 1.1 : 0.9}s ease-in-out ${landing.some(Boolean) ? 0.25 : 0}s`,
      }}
    >
      {shown.map((u, i) => {
        const at = landing[i];
        if (at)
          return round(
            u,
            { position: "absolute", left: at.left, top: at.top, width: at.size, height: at.size },
            `${Math.max(3, at.size * 0.02)}px`,
          );
        // where the hero card's picture comes up: the right two thirds, centred
        return round(
          u,
          {
            position: "absolute",
            left: `calc(${two ? 34 + i * 33 : 34}vw + (${two ? 33 : 66}vw - ${d}vh) / 2)`,
            top: `${(100 - d) / 2}vh`,
            width: `${d}vh`,
            height: `${d}vh`,
          },
          `${d * 0.025}vh`,
        );
      })}
    </div>
  );
}
