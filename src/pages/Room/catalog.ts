// Helpers over the catalog (LIVE_V1 §1.1): picker choices, schema defaults,
// and turning picker state into the spec forms room_service accepts.
//
// Nothing here knows about any particular plug-in. A new source, transition
// or preset in the catalog shows up in the pickers and gets a form from its
// schema without UI changes.

import type {
  Catalog,
  ParamSchema,
  Params,
  Profile,
  SceneSpec,
  SchemaProperty,
  TransitionSpec,
} from "./types";

export interface SceneChoice {
  /** "preset:<name>" or "source:<name>"; unique across both kinds. */
  key: string;
  kind: "preset" | "source";
  name: string;
  label: string;
  /** The source plug-in this choice renders with. */
  source: string;
  /** The preset's own params ({} for a raw source). */
  presetParams: Params;
  schema?: ParamSchema;
  /** The scene's own settings, kept per scene by the room (scene_settings); absent for a scene without them. */
  settings?: Record<string, SchemaProperty>;
  description?: string;
  /** The transition it opens and closes with, unless another is picked. */
  entrance?: string;
}

export interface TransitionChoice {
  key: string;
  label: string;
  transition: string;
  params: Params;
  description?: string;
}

/** Scene presets first, then the raw sources a person may pick (internal ones, like `image`, are hidden). */
export function sceneChoices(catalog: Catalog | null): SceneChoice[] {
  if (!catalog) return [];
  const sources = catalog.sources ?? [];
  const byName = new Map(sources.map((s) => [s.name, s]));
  const out: SceneChoice[] = [];
  for (const [name, p] of Object.entries(catalog.presets?.scenes ?? {})) {
    const src = byName.get(p.source);
    out.push({
      key: `preset:${name}`,
      kind: "preset",
      name,
      label: p.label || name,
      source: p.source,
      presetParams: p.params ?? {},
      schema: withSettings(src?.schema, p.settings),
      settings: p.settings,
      description: src?.description,
      entrance: src?.entrance,
    });
  }
  for (const s of sources) {
    if (s.internal) continue;
    out.push({
      key: `source:${s.name}`,
      kind: "source",
      name: s.name,
      label: s.label || s.name,
      source: s.name,
      presetParams: {},
      schema: s.schema,
      description: s.description,
      entrance: s.entrance,
    });
  }
  return out;
}

/** A plug-in's schema with a scene's own settings over it: theirs first and in their order, each keeping the plug-in's
 *  own hints (its group) where the scene says nothing. */
export function withSettings(schema: ParamSchema | undefined, settings?: Record<string, SchemaProperty>): ParamSchema | undefined {
  if (!settings) return schema;
  const props = schema?.properties ?? {};
  const own = Object.fromEntries(
    Object.entries(settings).map(([k, p]) => [k, { ...props[k], ...p, "x-ui": { ...props[k]?.["x-ui"], ...p["x-ui"] } }]),
  );
  const rest = Object.entries(props).filter(([k]) => !(k in own));
  return { ...schema, properties: { ...own, ...Object.fromEntries(rest) } };
}

export function transitionChoices(catalog: Catalog | null): TransitionChoice[] {
  if (!catalog) return [];
  const byName = new Map((catalog.transitions ?? []).map((t) => [t.name, t]));
  return Object.entries(catalog.presets?.transitions ?? {}).map(([name, p]) => ({
    key: name,
    label: p.label || name,
    transition: p.transition,
    params: p.params ?? {},
    description: byName.get(p.transition)?.description,
  }));
}

export function schemaDefaults(schema?: ParamSchema): Params {
  const out: Params = {};
  for (const [k, prop] of Object.entries(schema?.properties ?? {})) {
    if (prop.default !== undefined) out[k] = prop.default;
  }
  return out;
}

/** What "reset to preset" returns to: schema defaults overlaid with the preset's params. */
export function baseValues(choice: SceneChoice | undefined): Params {
  if (!choice) return {};
  return { ...schemaDefaults(choice.schema), ...choice.presetParams };
}

/** Maps a scene spec (any §1.1 form) to a picker key plus its param overrides. */
export function parseSceneSpec(spec: SceneSpec | undefined | null): { key: string; overrides: Params } | null {
  if (!spec) return null;
  if (typeof spec === "string") return { key: `preset:${spec}`, overrides: {} };
  if ("preset" in spec && spec.preset) return { key: `preset:${spec.preset}`, overrides: { ...(spec.params ?? {}) } };
  if ("source" in spec && spec.source) return { key: `source:${spec.source}`, overrides: { ...(spec.params ?? {}) } };
  return null;
}

/**
 * The scene spec to send. A preset with no overrides goes as its bare name;
 * otherwise {preset, params} or {source, params}, carrying only the overrides
 * (stream_service fills in the rest from the preset and the schema defaults).
 */
export function buildSceneSpec(choice: SceneChoice, overrides: Params): SceneSpec {
  const hasOverrides = Object.keys(overrides).length > 0;
  if (choice.kind === "preset") return hasOverrides ? { preset: choice.name, params: overrides } : choice.name;
  return { source: choice.name, params: overrides };
}

/** A stable key for a transition spec: the preset name, or "raw:<plug-in>" for an inline one. */
export function transitionSpecKey(spec: TransitionSpec | undefined | null): string | null {
  if (!spec) return null;
  if (typeof spec === "string") return spec;
  if ("preset" in spec && spec.preset) return spec.preset;
  if ("transition" in spec && spec.transition) return `raw:${spec.transition}`;
  return null;
}

export function describeSceneSpec(spec: SceneSpec | undefined | null, choices: SceneChoice[]): string {
  const parsed = parseSceneSpec(spec);
  if (!parsed) return "?";
  const c = choices.find((x) => x.key === parsed.key);
  const name = c?.label ?? parsed.key.replace(/^(preset|source):/, "");
  const n = Object.keys(parsed.overrides).length;
  return n ? `${name} (+${n} param${n === 1 ? "" : "s"})` : name;
}

export function describeTransitionSpec(spec: TransitionSpec | undefined | null, choices: TransitionChoice[]): string {
  const key = transitionSpecKey(spec);
  if (!key) return "default";
  return choices.find((c) => c.key === key)?.label ?? key;
}

export function profileLabel(name: string, p?: Profile): string {
  if (!p) return name;
  const size = p.w && p.h ? `${p.w}×${p.h}` : "";
  const fps = p.fps ? `@${p.fps}` : "";
  return [p.codec?.toUpperCase(), `${size}${fps}`, p.bitrate].filter(Boolean).join(" · ");
}

/** The fields to show, in schema order, minus any marked hidden. */
export function visibleProperties(schema?: ParamSchema): Array<[string, SchemaProperty]> {
  return Object.entries(schema?.properties ?? {}).filter(([, p]) => !p["x-ui"]?.hidden);
}

/** A momentary setting ("Put a log on"): true sent once is one press; it never has a value. */
export function isButton(prop: SchemaProperty | undefined): boolean {
  return prop?.["x-ui"]?.widget === "button";
}

/** The fields to show for these values: not hidden, and every `when` met. */
export function shownProperties(schema: ParamSchema | undefined, values: Params): Array<[string, SchemaProperty]> {
  return visibleProperties(schema).filter(([, p]) =>
    Object.entries(p["x-ui"]?.when ?? {}).every(([other, v]) => valuesEqual(values[other], v)),
  );
}

/** One row of a form. `auto`: the switch that hands this value to the scene, drawn as an Auto button on the same row. */
export interface SettingRow {
  key: string;
  prop: SchemaProperty;
  auto?: { key: string; prop: SchemaProperty; on: unknown; off: unknown };
}

/** The rows to show. A setting that waits only for a sibling switch to be off shares its row and is always there. */
export function settingRows(schema: ParamSchema | undefined, values: Params): SettingRow[] {
  const all = visibleProperties(schema);
  const pairs = new Map<string, NonNullable<SettingRow["auto"]>>();
  for (const [key, p] of all) {
    const when = Object.entries(p["x-ui"]?.when ?? {});
    const other = when.length === 1 ? all.find(([k]) => k === when[0][0]) : undefined;
    const sw = other?.[1]["x-ui"]?.switch;
    if (!other || !sw || !valuesEqual(sw.off, when[0][1])) continue;
    if (all.filter(([, q]) => other[0] in (q["x-ui"]?.when ?? {})).length > 1) continue; // one switch over several
    pairs.set(key, { key: other[0], prop: other[1], ...sw });
  }
  const taken = new Set([...pairs.values()].map((a) => a.key));
  const shown = new Set(shownProperties(schema, values).map(([k]) => k));
  return all.filter(([k]) => !taken.has(k) && (pairs.has(k) || shown.has(k))).map(([key, prop]) => ({ key, prop, auto: pairs.get(key) }));
}

export function valuesEqual(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (typeof a === "number" && typeof b === "number") return Math.abs(a - b) < 1e-9;
  if (typeof a === "string" && typeof b === "string") return a.toLowerCase() === b.toLowerCase();
  return JSON.stringify(a) === JSON.stringify(b);
}

/** Drops overrides that equal the base value, so specs stay minimal. */
export function pruneOverrides(overrides: Params, base: Params): Params {
  const out: Params = {};
  for (const [k, v] of Object.entries(overrides)) {
    if (!valuesEqual(v, base[k])) out[k] = v;
  }
  return out;
}

/** Clamps and rounds a number per its schema (the server clamps too; this keeps the UI honest). */
export function coerceNumber(prop: SchemaProperty, v: number): number {
  let x = v;
  if (typeof prop.minimum === "number") x = Math.max(prop.minimum, x);
  if (typeof prop.maximum === "number") x = Math.min(prop.maximum, x);
  if (prop.type === "integer") x = Math.round(x);
  return x;
}

export function numberStep(prop: SchemaProperty): number {
  const s = prop["x-ui"]?.step ?? prop.multipleOf;
  if (typeof s === "number" && s > 0) return s;
  if (prop.type === "integer") return 1;
  if (typeof prop.minimum === "number" && typeof prop.maximum === "number") {
    const span = prop.maximum - prop.minimum;
    return span > 0 ? Number((span / 100).toPrecision(1)) : 0.01;
  }
  return 0.01;
}

/** Formats a number to the precision its step implies. */
export function formatNumber(v: unknown, step: number): string {
  if (typeof v !== "number" || !Number.isFinite(v)) return "—";
  const decimals = Math.min(6, Math.max(0, Math.ceil(-Math.log10(step) - 1e-9)));
  return v.toFixed(decimals);
}
