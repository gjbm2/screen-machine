// Tests for the panel under the modes (panelData.ts, catalog.ts shownProperties / withSettings, settingsWriter.ts).
// Plain node, as sections.test.ts:
//   node --import ./scripts/node-ts-resolve.mjs --experimental-strip-types --test src/pages/Room/panelData.test.ts

import { test } from "node:test";
import assert from "node:assert/strict";
import { baseValues, isButton, sceneChoices, settingRows, shownProperties } from "./catalog.ts";
import { changedValues, modeHoldsScene, panelItems, panelRooms, presetName, scenesOfMode, settingDefaults, siblingsOf } from "./panelData.ts";
import { SettingsWriter, type SettingsBody } from "./settingsWriter.ts";
import type { Catalog, Library, ModeDef, SchemaProperty } from "./types.ts";

const scene = (name: string, tags: Record<string, unknown>) => ({ name, label: name, source: "x", tags });
const LIB = {
  scenes: [
    scene("hearth", { auto: false, modes: ["fireside"] }),
    scene("bonfire", { auto: false, modes: ["fireside"] }),
    scene("reef", { auto: false, modes: ["aquarium"] }),
    scene("cal-flash", { auto: false }),
    scene("clouds", { modes: ["ambient"] }),
    scene("smoke", { modes: ["ambient"] }),
    scene("lyrics", { modes: ["karaoke"] }),
    scene("stage", { modes: ["karaoke"] }),
  ],
} as unknown as Library;

const SETTINGS: Record<string, SchemaProperty> = {
  fire_size: { type: "number", minimum: 0, maximum: 1, default: 0.5 },
  time: { type: "string", enum: ["follow", "set"], default: "follow" },
  hour: { type: "number", minimum: 0, maximum: 24, default: 12, "x-ui": { when: { time: "set" } } },
  add_log: { type: "boolean", default: false, "x-ui": { widget: "button" } },
  style: { type: "string", default: "brick", "x-ui": { hidden: true } },
};

const names = (xs: { name: string }[]) => xs.map((x) => x.name);
const room = (id: string, ...screens: string[]) => ({ room: { id, name: id }, members: screens.map((s) => ({ id: s, name: s, session: `s-${s}` })) });

test("a mode's scenes: its held scene's siblings, its tags' pool, or the ones made for it", () => {
  const mode = (live: unknown) => ({ targets: { "screens.a": { value: { live } }, "hue.ne": { value: "off" } } }) as ModeDef;
  assert.deepEqual(names(scenesOfMode("fireside", mode({ scene: "hearth", auto: false }), LIB)), ["hearth", "bonfire"]);
  assert.deepEqual(names(scenesOfMode("fireside", mode("hearth"), LIB)), ["hearth", "bonfire"]);
  assert.deepEqual(names(scenesOfMode("quiet", mode({ scene_tags: ["modes:ambient"] }), LIB)), ["clouds", "smoke"]);
  assert.deepEqual(names(scenesOfMode("karaoke", mode({ auto: true }), LIB)), ["lyrics", "stage"]);
  assert.deepEqual(scenesOfMode("party", mode({ auto: true }), LIB), [], "the whole library: no list");
  assert.deepEqual(scenesOfMode("aquarium", mode({ scene: "reef" }), LIB), [], "only the one");
  assert.deepEqual(scenesOfMode("gallery", { targets: { "screens.a": { value: "art" } } } as ModeDef, LIB), []);
  assert.deepEqual(scenesOfMode("fireside", mode({ scene: "hearth" }), null), []);
});

test("siblings share a mode's word, and only held scenes have any", () => {
  assert.deepEqual(names(siblingsOf("hearth", LIB)), ["hearth", "bonfire"]);
  assert.deepEqual(names(siblingsOf("reef", LIB)), ["reef"]);
  assert.deepEqual(siblingsOf("cal-flash", LIB), []);
  assert.deepEqual(siblingsOf("clouds", LIB), []);
  assert.deepEqual(siblingsOf("gone", LIB), []);
  assert.deepEqual(siblingsOf("hearth", null), []);
});

test("a room shows while one of its live screens has a held scene", () => {
  const on: Record<string, string> = { n: "hearth", s: "hearth", lab: "clouds", vj: "reef" };
  const rooms = panelRooms([room("drawing", "n", "s"), room("lab", "lab"), room("studio", "vj"), room("empty")], (_, id) => on[id], LIB);
  assert.deepEqual(rooms.map((r) => r.id), ["drawing", "studio"]);
  assert.deepEqual([rooms[0].on, names(rooms[0].strip), rooms[0].scene], [["hearth"], ["hearth", "bonfire"], "hearth"]);
  assert.deepEqual([names(rooms[1].strip), rooms[1].scene], [[], "reef"]); // the only one: settings, no strip
});

test("different held scenes in one room: each ringed, the strip only", () => {
  const on: Record<string, string> = { n: "hearth", s: "bonfire" };
  const [r] = panelRooms([room("drawing", "n", "s")], (_, id) => on[id], LIB);
  assert.deepEqual([r.on, r.scene, names(r.strip)], [["hearth", "bonfire"], null, ["hearth", "bonfire"]]);
});

test("a held scene beside one the director picked: its settings show, and the room isn't all on it", () => {
  const on: Record<string, string> = { n: "hearth", s: "clouds" };
  const [r] = panelRooms([room("drawing", "n", "s")], (_, id) => on[id], LIB);
  assert.deepEqual([r.on, r.scene, r.scenes], [["hearth"], "hearth", ["hearth", "clouds"]]);
});

test("a scene's name from any spec", () => {
  assert.equal(presetName("hearth"), "hearth");
  assert.equal(presetName("preset:hearth"), "hearth");
  assert.equal(presetName("source:log_fire"), null);
  assert.equal(presetName({ preset: "hearth", params: {} }), "hearth");
  assert.equal(presetName({ source: "log_fire" }), null);
  assert.equal(presetName(null), null);
});

test("a mode holds a scene when a screen target names a held one", () => {
  const def = (live: unknown) => ({ targets: { "screens.vj": { value: { live } }, "light.a": { value: "off" } } }) as ModeDef;
  assert.equal(modeHoldsScene(def({ scene: "hearth", auto: false }), LIB), true);
  assert.equal(modeHoldsScene(def("reef"), LIB), true);
  assert.equal(modeHoldsScene(def({ auto: true }), LIB), false);
  assert.equal(modeHoldsScene(def({ scene: "clouds" }), LIB), false);
  assert.equal(modeHoldsScene(def({ scene: "hearth" }), null), false);
  assert.equal(modeHoldsScene({ targets: { "screens.vj": { value: "art" } } } as ModeDef, LIB), false);
  assert.equal(modeHoldsScene(undefined, LIB), false);
});

test("a mode's panel: known targets and blocks, in order; anything else is left out", () => {
  const panel = ["ambience.fire", { block: "karaoke" }, "blinds.gone", { block: "nope" }, { block: "constructor" }, 3, null];
  assert.deepEqual(panelItems(panel, { "ambience.fire": {} }, { karaoke: 1 }), [{ target: "ambience.fire" }, { block: "karaoke" }]);
  assert.deepEqual(panelItems(undefined, {}, {}), []);
  assert.deepEqual(panelItems(["ambience.fire"], null, {}), []);
});

test("visible settings: hidden ones out, `when` follows its sibling, the order kept", () => {
  const shown = (v: Record<string, unknown>) => shownProperties({ properties: SETTINGS }, v).map(([k]) => k);
  assert.deepEqual(shown({ time: "follow" }), ["fire_size", "time", "add_log"]);
  assert.deepEqual(shown({ time: "set" }), ["fire_size", "time", "hour", "add_log"]);
});

test("a setting that waits for a switch shares its row, always shown; other waits still hide", () => {
  const num = (when: Record<string, unknown>) => ({ type: "number", "x-ui": { when } });
  const sw = { type: "string", "x-ui": { switch: { on: "auto", off: "set" } } };
  const rows = (properties: Record<string, unknown>, v: Record<string, unknown>) =>
    settingRows({ properties } as Parameters<typeof settingRows>[0], v).map((r) => [r.key, r.auto?.key]);
  for (const wind of ["auto", "set"]) assert.deepEqual(rows({ wind: sw, breeze: num({ wind: "set" }) }, { wind }), [["breeze", "wind"]]);
  assert.deepEqual(rows({ wind: sw, a: num({ wind: "set" }), b: num({ wind: "set" }) }, { wind: "auto" }), [["wind", undefined]]);
  assert.deepEqual(rows({ wind: sw, a: num({ wind: "auto" }) }, { wind: "set" }), [["wind", undefined]]);
  assert.deepEqual(settingRows({ properties: SETTINGS }, { time: "set" }).map((r) => r.key), ["fire_size", "time", "hour", "add_log"]);
});

test("values: the scene's default, then the room's, then the finger's; a button and a stranger never", () => {
  assert.deepEqual(settingDefaults(SETTINGS), { fire_size: 0.5, time: "follow", hour: 12, style: "brick" });
  assert.deepEqual(changedValues(SETTINGS, { fire_size: 0.2, hour: 3, old: 1 }, { fire_size: 0.9, add_log: true }), { fire_size: 0.9, hour: 3 });
  assert.deepEqual(changedValues(SETTINGS, undefined, {}), {});
  assert.deepEqual(changedValues(undefined, { a: 1 }, {}), {});
});

test("a scene's settings lead its plug-in's params, keep their group, and set the defaults", () => {
  const catalog: Catalog = {
    sources: [
      {
        name: "log_fire",
        schema: {
          properties: {
            lift: { type: "number", default: 1, "x-ui": { group: "Calibration/Flame" } },
            fire_size: { type: "number", default: 0.1, "x-ui": { group: "Fire", label: "Size" } },
          },
        },
      },
    ],
    presets: {
      scenes: {
        hearth: { source: "log_fire", params: { lift: 2 }, settings: { fire_size: { default: 0.5, "x-ui": { label: "Fire size" } }, squids: { type: "number", default: 3 } } },
        plain: { source: "log_fire" },
      },
    },
  };
  const [hearth, plain] = sceneChoices(catalog);
  assert.deepEqual(Object.keys(hearth.schema?.properties ?? {}), ["fire_size", "squids", "lift"]);
  assert.deepEqual(hearth.schema?.properties?.fire_size, { type: "number", default: 0.5, "x-ui": { group: "Fire", label: "Fire size" } });
  assert.deepEqual(baseValues(hearth), { fire_size: 0.5, squids: 3, lift: 2 });
  assert.equal(plain.schema, catalog.sources?.[0].schema); // a scene without settings is as before
  assert.equal(isButton(SETTINGS.add_log), true);
  assert.equal(isButton(undefined), false);
});

// ── settingsWriter ──

/** A room that answers when told to. */
function rig() {
  const sent: { body: SettingsBody; ok: () => void; no: (e: Error) => void }[] = [];
  const w = new SettingsWriter((body) => new Promise((ok, no) => sent.push({ body, ok: () => ok(undefined), no })), () => {});
  return { w, sent, bodies: () => sent.map((s) => s.body) };
}
const tick = (ms = 0) => new Promise((r) => setTimeout(r, ms));

test("a drag: the first goes at once, one in flight, then only the last value", async () => {
  const { w, sent, bodies } = rig();
  for (const v of [0.1, 0.2, 0.3]) w.change("a", v);
  assert.deepEqual(bodies(), [{ set: { a: 0.1 } }]);
  await tick(230);
  assert.equal(sent.length, 1); // still in flight
  w.change("a", 0.4);
  sent[0].ok();
  await tick(5);
  assert.deepEqual(bodies()[1], { set: { a: 0.4 } });
  assert.deepEqual(w.held, { a: 0.4 });
  sent[1].ok();
  await tick();
  w.settle({ a: 0.4 }, { a: 0 });
  assert.deepEqual(w.held, {});
  w.close();
});

test("at most one per 200 ms when the room answers at once", async () => {
  const { w, sent, bodies } = rig();
  w.change("a", 1);
  sent[0].ok();
  await tick();
  w.change("a", 2);
  w.change("a", 3);
  assert.equal(sent.length, 1);
  await tick(230);
  assert.deepEqual(bodies(), [{ set: { a: 1 } }, { set: { a: 3 } }]);
  sent[1].ok();
  await tick();
  w.close();
});

test("a refusal lets go of what was refused, not of what the finger set since", async () => {
  const { w, sent } = rig();
  w.change("a", 1);
  await tick();
  w.change("b", 2);
  sent[0].no(new Error("no"));
  await tick();
  assert.deepEqual(w.held, { b: 2 });
  assert.equal((w.error as Error).message, "no");
  w.change("b", 3);
  assert.equal(w.error, null);
  await tick(230);
  sent[1].ok();
  await tick();
  w.close();
});

test("a press is sent once and never held", async () => {
  const { w, sent, bodies } = rig();
  w.press("add_log");
  assert.deepEqual(bodies(), [{ set: { add_log: true } }]);
  assert.deepEqual(w.held, {});
  sent[0].no(new Error("no"));
  await tick(230);
  assert.equal(sent.length, 1);
});

test("reset drops what was waiting, shows the scene's own values, and a change after it goes after it", async () => {
  const { w, sent, bodies } = rig();
  w.change("a", 1);
  w.change("a", 2);
  w.reset({ a: 0, b: 5 });
  w.change("b", 6);
  assert.deepEqual(w.held, { a: 0, b: 6 });
  sent[0].ok();
  await tick(230);
  sent[1].ok();
  await tick(230);
  assert.deepEqual(bodies(), [{ set: { a: 1 } }, { reset: true }, { set: { b: 6 } }]);
  sent[2].ok();
  await tick();
  w.settle({ b: 6 }, { a: 0, b: 5 });
  assert.deepEqual(w.held, {});
  w.close();
});

test("a stale status mid-drag changes nothing, and leaving the page sends the last value", async () => {
  const { w, sent, bodies } = rig();
  w.change("a", 1);
  sent[0].ok();
  await tick();
  w.change("a", 2);
  w.settle({ a: 2 }, {});
  assert.deepEqual(w.held, { a: 2 }); // not while it is still to be sent
  w.close();
  assert.deepEqual(bodies(), [{ set: { a: 1 } }, { set: { a: 2 } }]);
  sent[1].ok();
});
