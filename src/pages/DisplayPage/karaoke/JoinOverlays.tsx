// The karaoke screens' prompts for the singers (owner, 27 Nov), drawn by KaraokeLayer:
// - JoinCard: a QR code that opens the karaoke panel (/karaoke) on a phone. Large while karaoke rests (the room in a
//   karaoke mode, nothing playing: every screen), small in a corner while a song plays with nothing queued after it.
//   The address is the server's (routes/karaoke/join.py: the machine's LAN address when .env says localhost).
// - NextUp: towards the end of a song, who and what is next, so the next singer gets ready. Gentle: one banner that
//   fades in NEXT_UP_S before the end and stays, no ticking count (owner: "we don't want to be TOO aggressive about
//   countdowns, just enough to get the next person ready to roll"); a thin bar along its foot drains over the last
//   NEXT_UP_S, and as a song starts it says how long until the next singer is on (owner, 27 Nov: "a countdown bar
//   probably so next singer knows how long they have").

//
// Drawn over the live video, so cheap to composite (KaraokeLayer.tsx's head note): solid dark cards (no backdrop
// blur: that alone cost the kiosk 7-12% of the video's frames), one hard text shadow, the bar drained by a transform.

import { memo, type CSSProperties } from "react";
import { QRCodeSVG } from "qrcode.react";
import { CARD_TEXT } from "./fx";

export const NEXT_UP_S = 30; // the next-up banner, this long before the song's end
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
    "@keyframes smkRipple{0%{opacity:0;transform:scale(1)}10%{opacity:1;transform:scale(1.02)}70%,100%{opacity:0;transform:scale(1.5)}}",
  ].join("");
  document.head.appendChild(st);
}

/** The photos as overlapping rounds, ``size`` across (a CSS length); with a ``mood``, they come alive (FaceMood). */
export function Faces({ photos, size, mood }: { photos: string[]; size: string; mood?: FaceMood }) {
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
                  border: `calc(${size} * 0.05) solid ${GOLD}${mood === "ready" ? 0.95 : 0.55})`,
                  opacity: 0,
                  willChange: "transform, opacity",
                  animation: `smkRipple ${beat}s ease-out ${beatAt}s infinite`,
                }}
              />
            )}
            <img
              src={u}
              alt=""
              style={{
                position: "relative",
                display: "block",
                width: "100%",
                height: "100%",
                boxSizing: "border-box",
                borderRadius: "50%",
                objectFit: "cover",
                objectPosition: "50% 25%", // a riff is the whole scene: the face is in its upper part
                border: `${edge} solid rgba(255,255,255,0.9)`,
                boxShadow: "0 0.1em 0.4em rgba(0,0,0,0.6)",
                ...(mood
                  ? {
                      willChange: "transform",
                      animation: `${mood === "ready" ? "smkBeatReady" : "smkBeatCalm"} ${beat}s ease-in-out ${beatAt}s infinite`,
                    }
                  : {}),
              }}
            />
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
  opacity,
  left,
  inS,
}: {
  title: string;
  artist: string;
  singers?: string[];
  /** The next singers' own photos (KaraokeLayer). */
  photos?: string[];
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
        transform: `translateY(${(1 - opacity) * -1.5}vh)`,
        display: "flex",
        alignItems: "center",
        gap: "1.4vw",
        ...textStyle,
      }}
    >
      {/* the next singers' faces big, beside the words (owner, 2 Dec: "quite a bit bigger") */}
      {photos.length > 0 && <Faces photos={photos} size={NEXT_FACE} mood={inS != null ? "calm" : "ready"} />}
      <div style={{ minWidth: 0 }}>
      <div style={{ fontSize: "min(2.3vw, 38px)", fontWeight: 800, lineHeight: 1.15 }}>
        {singer ? `${singer}, you're up next` : "Up next"}
        {inS != null && (
          <span style={{ fontWeight: 600, opacity: 0.85, fontVariantNumeric: "tabular-nums" }}>
            {" "}
            · in {Math.floor(inS / 60)}:{String(Math.floor(inS % 60)).padStart(2, "0")}
          </span>
        )}
      </div>
      <div style={{ fontSize: "min(1.7vw, 28px)", opacity: 0.92, marginTop: "0.25em" }}>
        {singer ? `Get ready for ${song}` : song}
      </div>
      {left != null && inS == null && (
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
    </div>
  );
}

/** The up-next overlays' faces, across (a CSS length): about three lines of their headline. */
export const NEXT_FACE = "min(11vh, 7vw)";
