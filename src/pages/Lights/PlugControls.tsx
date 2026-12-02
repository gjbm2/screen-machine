// Light setup (Settings) › Smart plugs: Wi-Fi plugs the room switches on and off (room_service plugs_api.py;
// docs/PLUGS.md). Config-driven: none until one is added here into a room; each is then the target plug.<id>, which
// modes set like any other, with a card on the Room page. "Find plugs" looks on the house network (HomeKit, Tuya, Tapo
// plugs; ~15 s) and fills in the Add form; a plug can also be added by hand, or as Virtual (no device yet) to build
// modes before it is wired. The switch here tries it (through the room, so the room's belief follows). Remove takes it
// away (refused while a mode sets it). "Get keys from Smart Life" fetches every Tuya plug's local key by the app's QR
// login (the app's User Code, then scan the code shown here); a Tapo plug asks for the Tapo account once.

import { useCallback, useEffect, useState } from "react";
import { KeyRound, Plug, Plus, Search, Trash2 } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { useDeployment } from "@/hooks/useDeployment";
import { cn } from "@/lib/utils";
import { explainError, type RoomApi } from "@/pages/Room/api";
import { capabilityOn } from "@/shared/api/deployment";
import { Notice, Spinner } from "@/pages/Room/bits";
import { CARD_CLASS } from "@/pages/Room/theme";
import type { FoundPlug, PlugScan, PlugsView, SmartPlug } from "@/pages/Room/types";

const FIELD = "min-h-11 w-full rounded-xl border border-stone-300 bg-white px-3 text-base";

function PlugCard({ p, view, api, onChanged }: { p: SmartPlug; view: PlugsView; api: RoomApi; onChanged: () => void }) {
  const [busy, setBusy] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [on, setOn] = useState<boolean | null>(p.value === "on" ? true : p.value === "off" ? false : null);
  useEffect(() => setOn(p.value === "on" ? true : p.value === "off" ? false : null), [p.value]);
  const driver = view.drivers.find((d) => d.id === p.driver);
  const room = view.rooms.find((r) => r.id === p.room)?.name;
  const act = (fn: () => Promise<unknown>) => {
    setBusy(true);
    setErr(null);
    fn()
      .then(onChanged)
      .catch((x) => setErr(explainError(x)))
      .finally(() => setBusy(false));
  };
  const problem = p.unavailable || p.error;
  return (
    <div className={cn(CARD_CLASS, "space-y-2 px-3 py-3 sm:px-4")} data-testid={`plug-${p.id}`}>
      <div className="flex items-center gap-3">
        <Plug className="h-5 w-5 shrink-0 text-stone-500" aria-hidden />
        <div className="min-w-0 flex-1">
          <div className="truncate text-base font-semibold text-stone-800">{p.label}</div>
          <div className="truncate text-sm text-muted-foreground">
            {[room, driver?.label ?? p.driver, p.host].filter(Boolean).join(" · ")}
          </div>
        </div>
        <span className="text-sm text-stone-600">{on === null ? "Not read yet" : on ? "On" : "Off"}</span>
        <Switch
          checked={!!on}
          disabled={busy || !!p.unavailable}
          aria-label={`${p.label} on or off`}
          onCheckedChange={(v) => {
            setOn(v);
            act(() => api.setTargets({ [p.target]: v ? "on" : "off" }));
          }}
        />
      </div>
      {problem && <p className="text-sm text-rose-700">{problem}</p>}
      {err && <Notice tone="bad" className="text-base">{err}</Notice>}
      {removing ? (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm">Remove {p.label}?</span>
          <Button variant="destructive" disabled={busy} onClick={() => act(() => api.removePlug(p.id))} className="h-10 rounded-xl">
            {busy && <Spinner />} Remove
          </Button>
          <Button variant="outline" onClick={() => setRemoving(false)} className="h-10 rounded-xl">
            Keep it
          </Button>
        </div>
      ) : (
        <button
          type="button"
          onClick={() => setRemoving(true)}
          className="inline-flex min-h-10 items-center gap-1.5 text-sm text-stone-600 hover:text-rose-700"
        >
          <Trash2 className="h-4 w-4" aria-hidden /> Remove this plug
        </button>
      )}
    </div>
  );
}

function foundTitle(f: FoundPlug): string {
  if (f.name) return f.name;
  if (f.driver === "tapo") return "Tapo plug";
  if (f.driver === "tuya") return "Koogeek / Smart Life plug";
  return "HomeKit plug";
}

function foundWords(f: FoundPlug): string {
  const model = f.model?.replace(/\((UK|EU|US)\)$/, "");
  if (f.driver === "tapo")
    return [f.on == null ? null : f.on ? "On now" : "Off now", model ? `Tapo ${model}` : null, f.host, f.note]
      .filter(Boolean)
      .join(" · ");
  if (f.driver === "homekit")
    return [f.model, f.category, f.host, f.paired ? "already paired with a Home app" : null].filter(Boolean).join(" · ");
  return [f.host, f.key_known ? "key from Smart Life" : "its name comes with Get keys from Smart Life", f.note]
    .filter(Boolean)
    .join(" · ");
}

function AddPlug({ api, view, start, onAdded, onCancel }: {
  api: RoomApi; view: PlugsView; start: { driver: string; fields: Record<string, string>; label?: string };
  onAdded: () => void; onCancel: () => void;
}) {
  const [driver, setDriver] = useState(start.driver);
  const [fields, setFields] = useState<Record<string, string>>(start.fields);
  const [label, setLabel] = useState(start.label ?? "");
  const [room, setRoom] = useState(view.rooms[0]?.id ?? "");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const d = view.drivers.find((x) => x.id === driver);
  return (
    <form
      className={cn(CARD_CLASS, "space-y-3 px-3 py-3 sm:px-4")}
      data-testid="add-plug-form"
      onSubmit={(e) => {
        e.preventDefault();
        setBusy(true);
        setErr(null);
        api
          .addPlug(label.trim(), room, driver, fields)
          .then(onAdded)
          .catch((x) => setErr(explainError(x)))
          .finally(() => setBusy(false));
      }}
    >
      <h3 className="text-lg font-semibold text-stone-800">Add a plug</h3>
      <div role="radiogroup" aria-label="What kind of plug?" className="grid gap-2 sm:grid-cols-2">
        {view.drivers.map((x) => (
          <button
            key={x.id}
            type="button"
            role="radio"
            aria-checked={driver === x.id}
            onClick={() => setDriver(x.id)}
            className={cn(
              "rounded-xl border px-3 py-2 text-left",
              driver === x.id ? "border-teal-300 bg-teal-50" : "border-stone-200 bg-white hover:bg-stone-50",
            )}
          >
            <span className="block text-base font-semibold">{x.label}</span>
            <span className="block text-sm text-muted-foreground">{x.description}</span>
            {x.unavailable && <span className="block text-sm text-amber-700">Not yet: {x.unavailable}</span>}
          </button>
        ))}
      </div>
      <label className="block space-y-1">
        <span className="text-base font-medium">Name</span>
        <input value={label} onChange={(e) => setLabel(e.target.value)} placeholder="Christmas tree" maxLength={40} className={FIELD} />
      </label>
      {view.rooms.length > 1 && (
        <label className="block space-y-1">
          <span className="text-base font-medium">Room</span>
          <select value={room} onChange={(e) => setRoom(e.target.value)} className={FIELD}>
            {view.rooms.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name}
              </option>
            ))}
          </select>
        </label>
      )}
      {d?.fields.map((f) => (
        <label key={f.key} className="block space-y-1">
          <span className="text-base font-medium">
            {f.label}
            {f.account && d.account_saved ? " (kept: leave blank, or type to change)" : f.optional ? " (if needed)" : ""}
          </span>
          <input
            value={fields[f.key] ?? ""}
            onChange={(e) => setFields((o) => ({ ...o, [f.key]: e.target.value }))}
            type={f.secret ? "password" : "text"}
            autoComplete="off"
            className={FIELD}
          />
          {f.hint && <span className="block text-sm text-muted-foreground">{f.hint}</span>}
        </label>
      ))}
      {err && <Notice tone="bad" className="text-base">{err}</Notice>}
      <div className="flex gap-2">
        <Button type="submit" disabled={busy || !label.trim() || !room || !!d?.unavailable} className="h-11 rounded-xl px-5">
          {busy && <Spinner />} Add
        </Button>
        <Button type="button" variant="outline" onClick={onCancel} className="h-11 rounded-xl">
          Cancel
        </Button>
      </div>
    </form>
  );
}

/** The Tapo login, asked once above the found plugs: with it, Find plugs reads each plug's name in the Tapo app. */
function TapoAccount({ api, onSaved }: { api: RoomApi; onSaved: () => void }) {
  const [email, setEmail] = useState("");
  const [pw, setPw] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  return (
    <form
      className="space-y-2 rounded-xl border border-teal-200 bg-teal-50/60 px-3 py-3"
      data-testid="tapo-account"
      onSubmit={(e) => {
        e.preventDefault();
        setBusy(true);
        setErr(null);
        api
          .savePlugAccount("tapo", { username: email.trim(), password: pw })
          .then(onSaved)
          .catch((x) => setErr(explainError(x)))
          .finally(() => setBusy(false));
      }}
    >
      <p className="text-base font-medium">Sign in with your Tapo account to see their names</p>
      <p className="text-sm text-muted-foreground">
        The Tapo app's email and password. Kept on this machine for every Tapo plug; asked once.
      </p>
      <div className="grid gap-2 sm:grid-cols-2">
        <input value={email} onChange={(e) => setEmail(e.target.value)} type="email" placeholder="Email" autoComplete="off" className={FIELD} />
        <input value={pw} onChange={(e) => setPw(e.target.value)} type="password" placeholder="Password" autoComplete="off" className={FIELD} />
      </div>
      {err && <Notice tone="bad" className="text-base">{err}</Notice>}
      <Button type="submit" disabled={busy || !email.trim() || !pw} className="h-11 rounded-xl px-5">
        {busy && <Spinner />} {busy ? "Saving…" : "Show their names"}
      </Button>
    </form>
  );
}

/** Get keys from Smart Life: the app's User Code, then the app scans a QR code and approves; the room keeps every Tuya
 *  plug's local key (room_service smartlife.py). Polls every 2 s for up to 3 minutes. */
function SmartLifeKeys({ api, onDone, onCancel }: { api: RoomApi; onDone: () => void; onCancel: () => void }) {
  const [code, setCode] = useState("");
  const [qr, setQr] = useState<{ token: string; qr: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [got, setGot] = useState<{ name: string; key: boolean }[] | null>(null);
  useEffect(() => {
    if (!qr || got) return;
    let stop = false;
    const until = Date.now() + 180_000;
    const tick = () => {
      if (stop) return;
      if (Date.now() > until) {
        setErr("The app didn't approve it in time. Start again.");
        setQr(null);
        return;
      }
      api
        .smartLifePoll(qr.token, code.trim())
        .then((r) => {
          if (stop) return;
          if (r.done) {
            setGot(r.devices ?? []);
            onDone();
          } else window.setTimeout(tick, 2000);
        })
        .catch((x) => {
          if (!stop) setErr(explainError(x));
        });
    };
    const t = window.setTimeout(tick, 2000);
    return () => {
      stop = true;
      window.clearTimeout(t);
    };
  }, [qr, got, api, code, onDone]);
  return (
    <div className={cn(CARD_CLASS, "space-y-3 px-3 py-3 sm:px-4")} data-testid="smartlife-keys">
      <h3 className="text-lg font-semibold text-stone-800">Get keys from Smart Life</h3>
      {got ? (
        <>
          <p className="text-base">
            {got.filter((d) => d.key).length
              ? `Got keys for ${got.filter((d) => d.key).map((d) => d.name).join(", ")}.`
              : "Smart Life has no plugs on this account."}
          </p>
          <Button variant="outline" onClick={onCancel} className="h-11 rounded-xl">
            Done
          </Button>
        </>
      ) : qr ? (
        <>
          <p className="text-base">
            In the Smart Life app, tap the scan button (top right of Home), scan this, and confirm.
          </p>
          <div className="inline-block rounded-xl bg-white p-3">
            <QRCodeSVG value={qr.qr} size={220} />
          </div>
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <Spinner /> Waiting for the app…
          </p>
        </>
      ) : (
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            setBusy(true);
            setErr(null);
            api
              .smartLifeStart(code.trim())
              .then(setQr)
              .catch((x) => setErr(explainError(x)))
              .finally(() => setBusy(false));
          }}
        >
          <p className="text-sm text-muted-foreground">
            For Tuya plugs (Koogeek Life, Smart Life). The plug must be in the Smart Life app. The room keeps each plug's
            key and then works it on the house network, not through the cloud.
          </p>
          <label className="block space-y-1">
            <span className="text-base font-medium">The app's User Code</span>
            <input value={code} onChange={(e) => setCode(e.target.value)} autoComplete="off" className={FIELD} />
            <span className="block text-sm text-muted-foreground">
              Smart Life › Me › Settings (top right) › Account and Security › User Code
            </span>
          </label>
          <div className="flex gap-2">
            <Button type="submit" disabled={busy || !code.trim()} className="h-11 rounded-xl px-5">
              {busy && <Spinner />} Show the code to scan
            </Button>
            <Button type="button" variant="outline" onClick={onCancel} className="h-11 rounded-xl">
              Cancel
            </Button>
          </div>
        </form>
      )}
      {err && <Notice tone="bad" className="text-base">{err}</Notice>}
    </div>
  );
}

/** The smart plugs: each one added, Find plugs, and Add a plug. Nothing without the route (an older room). */
export function PlugControls({ api }: { api: RoomApi }) {
  const { deployment } = useDeployment();
  const [view, setView] = useState<PlugsView | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [scan, setScan] = useState<PlugScan | null>(null);
  const [scanning, setScanning] = useState(false);
  const [adding, setAdding] = useState<{ driver: string; fields: Record<string, string>; label?: string } | null>(null);
  const [keys, setKeys] = useState(false);
  const load = useCallback(() => {
    api
      .plugs()
      .then((v) => {
        setView(v);
        setErr(null);
      })
      .catch((e) => setErr(explainError(e)));
  }, [api]);
  useEffect(load, [load]);
  useEffect(() => {
    // the room reads each plug every 10 s: follow it (a plug just added says "Not read yet" until then)
    const t = window.setInterval(() => {
      if (document.visibilityState === "visible") load();
    }, 5000);
    return () => window.clearInterval(t);
  }, [load]);
  const findPlugs = () => {
    setScanning(true);
    api
      .scanPlugs()
      .then(setScan)
      .catch((e) => setErr(explainError(e)))
      .finally(() => setScanning(false));
  };

  if (capabilityOn(deployment, "plugs") === false || view?.enabled === false) return null;
  if (!view && !err) return null;
  const found = scan ? [...(scan.tapo ?? []), ...scan.tuya, ...scan.homekit] : [];
  return (
    <section aria-label="Smart plugs" className="space-y-2" data-testid="plug-controls">
      <h2 className="text-lg font-semibold text-stone-800">Smart plugs</h2>
      <p className="text-sm text-muted-foreground">
        Wi-Fi plugs the room switches on and off (Christmas lights, a lamp). Once added, modes can switch each one, and
        it has a card on the Room page.
      </p>
      {err && <Notice tone="bad" className="text-base">{err}</Notice>}
      {view?.plugs.map((p) => <PlugCard key={p.id} p={p} view={view} api={api} onChanged={load} />)}
      {view && !view.plugs.length && !adding && <p className="text-base text-muted-foreground">No plugs yet.</p>}

      {scan && (
        <div className={cn(CARD_CLASS, "space-y-2 px-3 py-3 sm:px-4")} data-testid="plug-scan">
          <div className="flex items-center gap-2 text-base font-semibold">
            Found on the house network {scanning && <Spinner />}
          </div>
          {!found.length && <p className="text-base text-muted-foreground">No plugs answered. Is it plugged in and on the Wi-Fi?</p>}
          {!!scan.tapo?.length && view && !view.drivers.find((x) => x.id === "tapo")?.account_saved && (
            <TapoAccount
              api={api}
              onSaved={() => {
                load();
                findPlugs();
              }}
            />
          )}
          {found.map((f, i) => (
            <div key={`${f.driver}-${f.device_id ?? i}`} className="flex flex-wrap items-center gap-2">
              <span className="min-w-0 flex-1">
                <span className="block text-base font-medium text-stone-800">{foundTitle(f)}</span>
                <span className="block text-sm text-muted-foreground">{foundWords(f)}</span>
              </span>
              {f.added_as ? (
                <span className="text-sm text-stone-500">Added</span>
              ) : (
                <Button
                  variant="outline"
                  className="h-10 rounded-xl"
                  onClick={() =>
                    setAdding({
                      driver: f.driver,
                      label: f.name ?? "",
                      fields: Object.fromEntries(
                        Object.entries({ host: f.host, port: f.port, device_id: f.device_id, version: f.version })
                          .filter(([, v]) => v !== null && v !== undefined && v !== "")
                          .map(([k, v]) => [k, String(v)]),
                      ),
                    })
                  }
                >
                  Add this one
                </Button>
              )}
            </div>
          ))}
          {scan.problems.map((p) => (
            <p key={p} className="text-sm text-amber-700">{p}</p>
          ))}
        </div>
      )}

      {view && adding && (
        <AddPlug
          key={JSON.stringify(adding)}
          api={api}
          view={view}
          start={adding}
          onCancel={() => setAdding(null)}
          onAdded={() => {
            setAdding(null);
            load();
          }}
        />
      )}

      {keys && (
        <SmartLifeKeys
          api={api}
          onDone={load}
          onCancel={() => {
            setKeys(false);
            setScan(null);
          }}
        />
      )}

      {view && !adding && !keys && (
        <div className="flex flex-wrap gap-2">
          <Button
            disabled={scanning}
            onClick={findPlugs}
            className="h-11 rounded-xl px-5 text-base"
            data-testid="find-plugs"
          >
            {scanning ? <Spinner /> : <Search aria-hidden />} {scanning ? "Looking (about 15 seconds)…" : "Find plugs"}
          </Button>
          <Button variant="outline" onClick={() => setAdding({ driver: "virtual", fields: {} })} className="h-11 rounded-xl px-5 text-base" data-testid="add-plug">
            <Plus aria-hidden /> Add a plug by hand
          </Button>
          <Button variant="outline" onClick={() => setKeys(true)} className="h-11 rounded-xl px-5 text-base" data-testid="smartlife-keys-open">
            <KeyRound aria-hidden /> Get keys from Smart Life
          </Button>
        </div>
      )}
    </section>
  );
}
