// Tests for Aim the spots' helpers (aim.ts). Plain node, like lib.test.ts:
//   node --experimental-strip-types --test src/pages/Lights/aim.test.ts

import { test } from "node:test";
import assert from "node:assert/strict";
import {
  AIM_KEEP_MS,
  AIM_STEPS,
  aimHeads,
  aimPlaces,
  aimWords,
  heldValues,
  isAimStep,
  parseAim,
  parseCircle,
  stepScale,
  teachWords, aimColours, defaultAimColour} from "./aim.ts";
import { parseCaps, parseSpace, rowsFromRig, LIGHTS_UI_DEFAULT } from "./lib.ts";

const SPOT_CAPS = {
  attrs: ["intensity", "colour", "pan", "tilt", "gobo"],
  moves: true,
  pan: { min: -270, max: 270, fine: true, limits: null },
  tilt: { min: -135, max: 135, fine: true, limits: null },
  colour: "wheel",
  gobo_slots: [{ slot: 0, name: "Open", open: true }, { slot: 1, name: "Dots", open: false }],
};
const PAR_CAPS = { attrs: ["intensity", "colour"], moves: false, pan: null, tilt: null, colour: "mix" };

function rig() {
  return {
    fixtures: [
      { id: "gigbar-a.spot2", label: "Bar A spot 2", kind: "lamp", type: "gigbar-spot", caps: SPOT_CAPS, setup: {} },
      { id: "gigbar-a.par1", label: "Bar A par 1", kind: "lamp", type: "gigbar-par", caps: PAR_CAPS, setup: {} },
      { id: "gigbar-a.spot1", label: "Bar A spot 1", kind: "lamp", type: "gigbar-spot", caps: SPOT_CAPS, setup: {} },
      { id: "gigbar-b.spot10", label: "Bar B spot 10", kind: "lamp", type: "gigbar-spot", caps: SPOT_CAPS, setup: {} },
    ],
  };
}

test("aimHeads: only the lights that move, by name in number order", () => {
  const heads = aimHeads(rowsFromRig(rig()));
  assert.deepEqual(heads.map((r) => r.id), ["gigbar-a.spot1", "gigbar-a.spot2", "gigbar-b.spot10"]);
  assert.deepEqual(aimHeads([]), []);
});

test("aimPlaces: the room's points and areas with a place, in its order", () => {
  const space = parseSpace({
    targets: [
      { name: "singer", label: "Singer's spot", kind: "point", at: [1, 2, 1] },
      { name: "dance-floor", label: "Dance floor", kind: "region", at: [2.5, 5, 0] },
      { name: "gigbar-a.spot1", label: "Bar A spot 1", kind: "appliance", at: [4, 1, 2] },
      { name: "floor", label: "Floor", kind: "surface", at: [2.5, 5, 0] },
      { name: "nowhere", label: "Nowhere", kind: "point", at: null },
    ],
  });
  assert.deepEqual(aimPlaces(space).map((t) => t.name), ["singer", "dance-floor"]);
  assert.deepEqual(aimPlaces(null), []);
});

test("steps: 0.5°, 2° and 10° (owner, 5 Dec: 5° nudges moved too much); arrows nudge by the step, drags scale with it", () => {
  assert.deepEqual([...AIM_STEPS], [0.5, 2, 10]);
  assert.deepEqual(stepScale(0.5), { nudge: 0.5, perPx: 0.05 });
  assert.deepEqual(stepScale(2), { nudge: 2, perPx: 0.15 });
  assert.deepEqual(stepScale(10), { nudge: 10, perPx: 0.6 });
  assert.ok(isAimStep(2) && !isAimStep(5) && !isAimStep("2") && !isAimStep(Number("x")));
  assert.ok(AIM_KEEP_MS < LIGHTS_UI_DEFAULT.idle_s * 1000 / 2);      // held well inside the hand-back
});

test("parseAim and aimWords: saved, a guess, out of reach, and why there's neither", () => {
  const saved = parseAim({ pan: 12.5, tilt: -40, reachable: true, from: "saved", point: "piano" });
  assert.deepEqual(saved, { pan: 12.5, tilt: -40, reachable: true, from: "saved", rms_deg: null, worst_point: null });
  assert.equal(aimWords(saved), "Saved aim");
  const guess = parseAim({ pan: 84, tilt: -85.5, reachable: true, from: "guess", fit: { rms_deg: 3.17, worst_point: "nw-floor", samples: 5 } });
  assert.equal(guess?.worst_point, "nw-floor");
  assert.equal(aimWords(guess), "Guess (±3°)");
  assert.equal(aimWords(parseAim({ pan: 1, tilt: 2, reachable: false, from: "guess", fit: { rms_deg: 0.2 } })), "Guess (±1°): out of its reach");
  for (const bad of [null, "x", { pan: 1, tilt: 2 }, { pan: "1", tilt: 2, from: "saved" }, { pan: NaN, tilt: 2, from: "guess" }]) {
    assert.equal(parseAim(bad), null);
  }
  assert.equal(aimWords(null, { code: "not_taught", samples: 2 }), "Not aimed here yet · 2 of 3 places");
  assert.equal(aimWords(null, { code: "not_taught", samples: 0 }), "Not aimed here yet");
  assert.equal(aimWords(null, { code: "no_guess", samples: 3 }), "Not aimed here yet · its places are too alike to guess");
  assert.equal(aimWords(null), "Not aimed here yet");
});

test("teachWords", () => {
  assert.equal(teachWords(1, "Point it at 3 places so it learns where it hangs (1 so far).", null), "Learnt 1. Point it at 3 places so it learns where it hangs (1 so far).");
  assert.equal(teachWords(4, "Good (within 4°).", 2.094), "Learnt 4. Good (within 4°). (2.1°)");
  assert.equal(teachWords(2, null, 1.5), "Learnt 2.");
});

test("parseCircle reads anything", () => {
  assert.deepEqual(parseCircle({ running: true, heads: ["a", 3, "b"], left_s: 41.7 }), { running: true, heads: ["a", "b"], left_s: 41.7 });
  assert.deepEqual(parseCircle(null), { running: false, heads: [], left_s: 0 });
  assert.deepEqual(parseCircle({ running: "yes", left_s: Infinity }), { running: false, heads: [], left_s: 0 });
});

test("heldValues: lit white with the Open pattern, or dark; colour and pattern only where the light has them", () => {
  const spot = parseCaps(SPOT_CAPS);
  assert.deepEqual(heldValues(10, -20, true, spot), { pan: 10, tilt: -20, intensity: 1, colour: "#ffffff", gobo: 0 });
  assert.deepEqual(heldValues(10, -20, false, spot).intensity, 0);
  const open2 = parseCaps({ ...SPOT_CAPS, gobo_slots: [{ slot: 1, name: "Dots", open: false }, { slot: 2, name: "Open", open: true }] });
  assert.equal(heldValues(0, 0, true, open2).gobo, 2);
  assert.deepEqual(heldValues(0, 0, true, parseCaps({ attrs: ["intensity", "pan", "tilt"], moves: true })), { pan: 0, tilt: 0, intensity: 1 });
  assert.deepEqual(heldValues(0, 0, true, null), { pan: 0, tilt: 0, intensity: 1 });
});

test("Calculate with too few places of its own: a rough aim from where its bar hangs", () => {
  const a = parseAim({ pan: 10, tilt: 20, reachable: true, from: "room", point: "piano", fit: { samples: 1 } });
  assert.ok(a && a.from === "room");
  assert.equal(aimWords(a), "Rough: from where its bar hangs");
});

test("each head takes its own colour while it is aimed, from what its wheel has", () => {
  const caps = { colour_slots: [{ slot: 1, name: "Open", hex: "#ffffff" }, { slot: 2, name: "Red", hex: "#ff0000" },
    { slot: 5, name: "Green", hex: "#00ff00" }, { slot: 6, name: "Blue", hex: "#0000ff" }] } as never;
  assert.deepEqual([0, 1, 2, 3].map((n) => defaultAimColour(caps, n)), ["#ff0000", "#00ff00", "#0000ff", "#ff0000"]);
  assert.equal(aimColours(caps)[0].hex, "#ffffff");
  assert.equal(defaultAimColour(null, 0), "#ffffff");
});
