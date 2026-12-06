// Tonight's singers on the karaoke screen (owner, 6 Dec: "during pre-state (before any songs in playlist, etc.) when we
// add singers, they should appear on screen"; "just show their headshot circles in a sensible centered, etc.
// arrangement so they add immediately"). Each name is a round (their photo framed on the face, else their initials),
// in centred rows that get smaller as more come; a new one pops in where it lands, the others stay put. At the End
// show the same rounds stand in for the picture of everyone until it is made (routes/karaoke/wrap.py), then the
// picture takes the whole screen.

import { useRef, type CSSProperties } from "react";
import { type FaceCrop } from "./JoinOverlays";
import { CARD_TEXT } from "./fx";

const FONT = "'Segoe UI', 'Helvetica Neue', Arial, sans-serif";

/** The round's size for so many: they all fit in the space they are given. */
function sizeFor(n: number): number {
  return n <= 3 ? 20 : n <= 6 ? 16 : n <= 10 ? 13 : n <= 15 ? 10.5 : n <= 24 ? 8.5 : 7;
}

function initials(name: string): string {
  const w = name.trim().split(/\s+/).filter(Boolean);
  return ((w[0]?.[0] ?? "") + (w.length > 1 ? (w[w.length - 1][0] ?? "") : "")).toUpperCase();
}

function hue(name: string): number {
  let h = 0;
  for (const c of name.toLowerCase()) h = (h * 31 + c.charCodeAt(0)) % 360;
  return h;
}

function framed(c: FaceCrop | undefined): CSSProperties {
  if (!c || !(c.sw > 0) || !(c.sh > 0)) {
    return { display: "block", width: "100%", height: "100%", objectFit: "cover", objectPosition: "50% 25%" };
  }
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

/** The names in the order they first came: one taken off goes, the rest keep their places. */
function useSteady(names: string[]): string[] {
  const order = useRef<string[]>([]);
  const now = new Set(names.map((n) => n.toLowerCase()));
  const kept = order.current.filter((n) => now.has(n.toLowerCase()));
  const seen = new Set(kept.map((n) => n.toLowerCase()));
  order.current = [...kept, ...names.filter((n) => !seen.has(n.toLowerCase()))];
  return order.current;
}

export function Lineup({
  names,
  photos,
  crops,
  title,
  wide = false,
}: {
  names: string[];
  photos?: Record<string, string>;
  crops?: Record<string, FaceCrop>;
  title?: string;
  /** The whole screen (the End show); else the space left of the join card. */
  wide?: boolean;
}) {
  const shown = useSteady(names);
  const vh = sizeFor(shown.length) * (wide ? 1.15 : 1);
  const size = `${vh}vh`;
  return (
    <div
      data-sm-karaoke-lineup=""
      style={{
        position: "absolute",
        left: wide ? "5vw" : "4vw",
        right: wide ? "5vw" : "38vw",
        top: "10vh",
        bottom: "18vh",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        gap: "4vh",
        fontFamily: FONT,
      }}
    >
      {title && (
        <div style={{ ...CARD_TEXT, fontSize: wide ? "4.4vw" : "3vw", fontWeight: 800, textAlign: "center" }}>
          {title}
        </div>
      )}
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignContent: "center",
          gap: `${vh * 0.32}vh ${vh * 0.26}vh`,
        }}
      >
        {shown.map((n, i) => {
          const src = photos?.[n];
          return (
            <div
              key={n.toLowerCase()}
              style={{
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                width: `${vh * 1.25}vh`,
                animation: `smkFaceIn 0.65s cubic-bezier(.3,1.4,.5,1) ${Math.min(i, 12) * 0.06}s both`,
              }}
            >
              <span
                style={{
                  position: "relative",
                  display: "block",
                  width: size,
                  height: size,
                  boxSizing: "border-box",
                  borderRadius: "50%",
                  overflow: "hidden",
                  background: src ? "#222" : `hsl(${hue(n)} 55% 42%)`,
                  border: `${vh * 0.04}vh solid rgba(255,255,255,0.9)`,
                  boxShadow: "0 0.6vh 2vh rgba(0,0,0,0.6)",
                }}
              >
                {src ? (
                  <img src={src} alt="" style={framed(crops?.[src])} />
                ) : (
                  <span
                    style={{
                      position: "absolute",
                      inset: 0,
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      color: "#fff",
                      fontWeight: 800,
                      fontSize: `${vh * 0.4}vh`,
                    }}
                  >
                    {initials(n)}
                  </span>
                )}
              </span>
              <span
                style={{
                  ...CARD_TEXT,
                  marginTop: "0.8vh",
                  maxWidth: "100%",
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                  whiteSpace: "nowrap",
                  fontSize: `${Math.max(1.9, vh * 0.17)}vh`,
                  fontWeight: 700,
                }}
              >
                {n}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

/** The End show's picture of everyone, the whole screen, with the words over its top. */
export function WrapPicture({ src, title }: { src: string; title: string }) {
  return (
    <div data-sm-karaoke-wrap="" style={{ position: "absolute", inset: 0, background: "#000", fontFamily: FONT }}>
      <img
        src={src}
        alt=""
        style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover" }}
      />
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          top: 0,
          padding: "5vh 0 9vh",
          background: "linear-gradient(rgba(0,0,0,0.55), rgba(0,0,0,0))",
          textAlign: "center",
        }}
      >
        <div style={{ ...CARD_TEXT, fontSize: "4.4vw", fontWeight: 800 }}>{title}</div>
      </div>
    </div>
  );
}
