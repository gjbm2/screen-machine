// Who sings: one name or several (owner, 27 Nov: "optionally note who is singing which song (needs a quick drop-down /
// auto-complete in a given session because e.g. you don't want to have to type out everyone's name repeatedly"; "needs
// to be poss. to add more than 1 singer"). The screens use it: "Clare & Tom, you're up next"
// (DisplayPage/karaoke/JoinOverlays.tsx), "Clare & Tom sing" on the intro card.
//
// - NamePicker: the names as chips (× takes one off), a box to type a new one (Enter or a comma adds it), and
//   tonight's names (the session on's names: KaraokeState.singers) as one-tap chips, filtered as you type.
// - askSingers / SingerAsk: picking a song to queue asks "Who's singing?" there and then (owner, 27 Nov: a box of its
//   own above the search read as orphaned; "better would be if after selecting the song, the 'who's singing' drop
//   down menu appeared"). It starts empty (owner, 27 Nov: the same person rarely sings two in a row); Nobody adds it
//   unsung; closing it adds nothing. It remembers its names on this phone, so whoever adds from their own
//   phone sets them once; whoever adds for others taps each song's names from tonight's. Every song added from this
//   page carries them (singersNow()).
// - SingerTag: a queue entry's singers, tapped to change them (NamePicker in a dialog); without onChange, read only.
// Small on a phone (owner, 27 Nov: "you may need to make fonts slightly smaller for mobile display"), sm: and up as
// the rest of the panel.

import {
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
  type PointerEvent,
} from "react";
import {
  Camera,
  Image as ImageIcon,
  Images,
  ListMusic,
  Loader2,
  MicVocal,
  Plus,
  X,
  ChevronDown,
  ImageOff,
  RotateCcw,
  Sparkles,
  Trash2,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { karaoke, type SingerRiff } from "@/shared/api/karaoke";
import { cn } from "@/lib/utils";
import { THEME_CLASS } from "@/pages/Room/theme";

const KEY = "karaoke.singers";
const OLD_KEY = "karaoke.singer"; // the first version: one name
const MAX = 30;
const MAX_NAMES = 8;
const SUGGEST = 10;

const tidy = (s: string) => s.replace(/\s+/g, " ").trim().slice(0, MAX);
const has = (list: string[], n: string) =>
  list.some((x) => x.toLowerCase() === n.toLowerCase());
export const namesText = (n: string[]) =>
  n.length < 2
    ? (n[0] ?? "")
    : `${n.slice(0, -1).join(", ")} & ${n[n.length - 1]}`;

/** The names songs added from this phone go under ([]: nobody said). */
export function singersNow(): string[] {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) ?? "null");
    if (Array.isArray(v)) return v.map((x) => tidy(String(x))).filter(Boolean);
    const one = tidy(localStorage.getItem(OLD_KEY) ?? "");
    return one ? [one] : [];
  } catch {
    return [];
  }
}

// ---- the singers' own photos (owner, 28 Nov: "optionally for singers to upload photo (e.g. from phone camera),
// exposed ... by e.g. clicking their lozenge"; the screens show them, and the photo scenes: routes/karaoke/singer_photos.py).
// Every name's photo URL, from /state (setPhotos) or an upload's reply, shared by every chip on the page.
let photoMap: Record<string, string> = {};
let riffMap: Record<string, SingerRiff[]> = {};
const photoSubs = new Set<() => void>();
/** The photos (and, from /state, the riffs on them: singer_riffs.py) every chip shows. */
export function setPhotos(
  m: Record<string, string> | undefined,
  riffs?: Record<string, SingerRiff[]>,
) {
  const next = m ?? {};
  const nextRiffs = riffs ?? riffMap;
  if (JSON.stringify([next, nextRiffs]) === JSON.stringify([photoMap, riffMap]))
    return;
  photoMap = next;
  riffMap = nextRiffs;
  photoSubs.forEach((f) => f());
}
const photoOf = (m: Record<string, string>, n: string) =>
  m[n] ??
  Object.entries(m).find(([k]) => k.toLowerCase() === n.toLowerCase())?.[1];
const subscribe = (f: () => void) => (
  photoSubs.add(f),
  () => photoSubs.delete(f)
);
function usePhotos() {
  return useSyncExternalStore(subscribe, () => photoMap);
}
function useRiffs() {
  return useSyncExternalStore(subscribe, () => riffMap);
}

const PHOTO_PX = 1600; // as the server keeps it: a phone's 12 MP photo goes up as ~300 kB, not 5 MB

/** The picked file, upright (the browser reads its orientation) and at most PHOTO_PX, as a JPEG; else the file. */
async function shrink(file: File): Promise<Blob> {
  try {
    const bmp = await createImageBitmap(file, {
      imageOrientation: "from-image",
    });
    const k = Math.min(1, PHOTO_PX / Math.max(bmp.width, bmp.height));
    const c = document.createElement("canvas");
    c.width = Math.round(bmp.width * k);
    c.height = Math.round(bmp.height * k);
    c.getContext("2d")!.drawImage(bmp, 0, 0, c.width, c.height);
    bmp.close();
    const b = await new Promise<Blob | null>((ok) =>
      c.toBlob(ok, "image/jpeg", 0.88),
    );
    return b ?? file;
  } catch {
    return file;
  }
}

/** One name as a chip: its photo (or a small camera) and the name; tapping it takes or picks a photo (the phone offers
 *  its camera or its gallery), or with one already, a new one or none. × takes the name off. */
function NameChip({
  name,
  onRemove,
  onShow,
}: {
  name: string;
  onRemove: () => void;
  /** Their songs only in the queue (Singers' chips: the menu's first item). */
  onShow?: (name: string) => void;
}) {
  const photo = photoOf(usePhotos(), name);
  const riffMapNow = useRiffs();
  const riffs =
    riffMapNow[name] ??
    Object.entries(riffMapNow).find(
      ([k]) => k.toLowerCase() === name.toLowerCase(),
    )?.[1];
  // the riffs once the generator has started on them (queued only: no generator yet, nothing to show)
  // Riffs for any photo (its gallery also makes your own); RiffGallery needs the list, empty or not
  const hasRiffs = !!photo;
  const [gallery, setGallery] = useState(false);
  // Two inputs (owner, 28 Nov: "should also allow from camera"): Android's Chrome and Brave open the system photo
  // picker for an image-only file input, which has no camera; capture="user" opens the front camera itself.
  const file = useRef<HTMLInputElement>(null);
  const cam = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const pick = () => file.current?.click();
  const shoot = () => cam.current?.click();
  const send = async (f: File | undefined) => {
    if (!f) return;
    setBusy(true);
    setFailed(false);
    try {
      setPhotos((await karaoke.singerPhoto(name, await shrink(f))).photos);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };
  const face = busy ? (
    <Loader2 className="h-3 w-3 animate-spin sm:h-3.5 sm:w-3.5" />
  ) : photo ? (
    <img
      src={photo}
      alt=""
      className="h-5 w-5 rounded-full object-cover sm:h-6 sm:w-6"
    />
  ) : (
    <Camera
      className={cn(
        "h-3 w-3 sm:h-3.5 sm:w-3.5",
        failed ? "text-red-600" : "opacity-50",
      )}
    />
  );
  const [menu, setMenu] = useState(false);
  // The chip (owner, 28 Nov: "just do a drop down option on the lozenge and delete is one item"; then "too fiddly to
  // get drop down vs. select ... all lozenge clicks drive the drop down menu"): a tap anywhere opens its menu.
  return (
    <span
      className={cn(
        "flex max-w-[11rem] items-center rounded-full bg-primary/10 py-0.5 text-xs font-medium sm:text-sm",
        photo && !busy ? "pl-0.5" : "pl-1.5",
      )}
    >
      {[file, cam].map((r, i) => (
        <input
          key={i}
          ref={r}
          type="file"
          accept="image/*"
          capture={r === cam ? "user" : undefined}
          hidden
          onChange={(e) => {
            void send(e.target.files?.[0]);
            e.target.value = "";
          }}
        />
      ))}
      <DropdownMenu open={menu} onOpenChange={setMenu}>
        <DropdownMenuTrigger asChild>
          <button
            type="button"
            aria-label={name}
            className="flex min-w-0 items-center gap-1 rounded-full pr-1 outline-none"
          >
            {face}
            <span className="truncate">{name}</span>
            <ChevronDown className="h-3 w-3 shrink-0 text-muted-foreground/70 sm:h-3.5 sm:w-3.5" />
          </button>
        </DropdownMenuTrigger>
        <DropdownMenuContent
          align="start"
          className={THEME_CLASS}
          onCloseAutoFocus={(e) => e.preventDefault()}
        >
          {onShow && (
            <DropdownMenuItem onSelect={() => onShow(name)}>
              <ListMusic className="mr-2 h-4 w-4" /> Their songs
            </DropdownMenuItem>
          )}
          {photo && hasRiffs && (
            <DropdownMenuItem onSelect={() => setGallery(true)}>
              <Images className="mr-2 h-4 w-4" /> Riffs ·{" "}
              {(riffs ?? []).filter((r) => r.state === "done").length}
            </DropdownMenuItem>
          )}
          <DropdownMenuItem onSelect={shoot}>
            <Camera className="mr-2 h-4 w-4" /> Take photo
          </DropdownMenuItem>
          <DropdownMenuItem onSelect={pick}>
            <ImageIcon className="mr-2 h-4 w-4" /> Choose photo
          </DropdownMenuItem>
          {photo && (
            <DropdownMenuItem
              onSelect={async () =>
                setPhotos(
                  (await karaoke.dropSingerPhoto(name).catch(() => null))
                    ?.photos ?? photoMap,
                )
              }
            >
              <ImageOff className="mr-2 h-4 w-4" /> Remove photo
            </DropdownMenuItem>
          )}
          <DropdownMenuItem onSelect={onRemove}>
            <X className="mr-2 h-4 w-4" /> Remove {name}
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      {photo && (
        <RiffGallery
          open={gallery}
          onOpenChange={setGallery}
          name={name}
          photo={photo}
          riffs={riffs ?? []}
        />
      )}
    </span>
  );
}

/** A singer's photo and the AI's riffs on it, three across; one tapped fills the dialog (tapped again: back). */
function RiffGallery({
  open,
  onOpenChange,
  name,
  photo,
  riffs,
}: {
  open: boolean;
  onOpenChange: (v: boolean) => void;
  name: string;
  photo: string;
  riffs: SingerRiff[];
}) {
  const tiles: {
    label: string;
    url?: string;
    state: string;
    scene?: string;
  }[] = [
    { label: "The photo", url: photo, state: "done" },
    ...riffs.filter((r) => r.state !== "failed"),
  ];
  const [doing, setDoing] = useState(false);
  // Make your own (owner, 28 Nov: "a 'create new' panel under riffs with a prompt text ... kids will enjoy dressing
  // themselves up"): made next, ahead of the scenes.
  const [own, setOwn] = useState("");
  const [ownSaid, setOwnSaid] = useState<string | null>(null); // the server's no (child mode), under the box
  const riffOp = async (scene: string, op: "delete" | "remake") => {
    setDoing(true);
    try {
      setPhotos(photoMap, (await karaoke.singerRiff(name, scene, op)).riffs);
      setBigAt(null);
    } finally {
      setDoing(false);
    }
  };
  // One picture large; swipe (or the arrow keys) for the next made one (owner, 28 Nov: "possible to swipe left /
  // right on riffs"), tap it for the grid again.
  const made = tiles.filter((t) => t.url);
  const [bigAt, setBigAt] = useState<number | null>(null);
  const big = bigAt != null ? made[Math.min(bigAt, made.length - 1)] : null;
  const step = (d: number) =>
    setBigAt((i) => (i == null ? i : (i + d + made.length) % made.length));
  const swipe = useRef<{ x: number; y: number } | null>(null);
  const [dx, setDx] = useState(0);
  return (
    <Dialog
      open={open}
      onOpenChange={(v) => {
        setBigAt(null);
        onOpenChange(v);
      }}
    >
      <DialogContent
        className={cn(
          THEME_CLASS,
          "w-[calc(100vw-2rem)] max-w-lg gap-3 p-3 sm:p-4",
        )}
        onOpenAutoFocus={(e) => e.preventDefault()}
        onKeyDown={(e) => {
          if (big && e.key === "ArrowRight") step(1);
          else if (big && e.key === "ArrowLeft") step(-1);
        }}
      >
        <DialogHeader>
          <DialogTitle className="text-base">{name}</DialogTitle>
          <DialogDescription className="sr-only">
            {name}'s photo and riffs
          </DialogDescription>
        </DialogHeader>
        {big ? (
          <div
            className="relative touch-pan-y select-none overflow-hidden"
            onTouchStart={(e) => {
              swipe.current = {
                x: e.touches[0].clientX,
                y: e.touches[0].clientY,
              };
            }}
            onTouchMove={(e) => {
              const s0 = swipe.current;
              if (!s0) return;
              const mx = e.touches[0].clientX - s0.x;
              if (Math.abs(mx) > Math.abs(e.touches[0].clientY - s0.y))
                setDx(mx);
            }}
            onTouchEnd={() => {
              if (dx < -50) step(1);
              else if (dx > 50) step(-1);
              swipe.current = null;
              setDx(0);
            }}
          >
            <button
              type="button"
              onClick={() => setBigAt(null)}
              className="block w-full outline-none"
            >
              <img
                src={big.url!}
                alt=""
                draggable={false}
                className="max-h-[70vh] w-full rounded-xl object-contain"
                style={{
                  transform: `translateX(${dx}px)`,
                  transition: dx ? "none" : "transform 200ms ease-out",
                }}
              />
            </button>
            <div className="mt-1.5 flex items-center gap-2 text-xs text-muted-foreground">
              <span className="min-w-0 flex-1 truncate">
                {big.label}
                {made.length > 1 && (
                  <span className="ml-2 tabular-nums">
                    {made.indexOf(big) + 1} / {made.length}
                  </span>
                )}
              </span>
              {big.scene && (
                <>
                  <Button
                    variant="ghost"
                    size="sm"
                    className="h-8 px-2"
                    disabled={doing}
                    onClick={() => riffOp(big.scene!, "remake")}
                  >
                    <RotateCcw className="mr-1 h-3.5 w-3.5" /> Remake
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    className="h-8 px-2 hover:text-red-700"
                    disabled={doing}
                    onClick={() => riffOp(big.scene!, "delete")}
                  >
                    <Trash2 className="mr-1 h-3.5 w-3.5" /> Delete
                  </Button>
                </>
              )}
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-3 gap-2">
            {tiles.map((r, i) => (
              <div key={i} className="overflow-hidden rounded-xl bg-stone-100">
                {r.url ? (
                  <button
                    type="button"
                    onClick={() => setBigAt(made.indexOf(r))}
                    className="block w-full outline-none"
                  >
                    <img
                      src={r.url}
                      alt=""
                      className="aspect-square w-full object-cover"
                    />
                  </button>
                ) : (
                  <div className="flex aspect-square w-full items-center justify-center text-muted-foreground">
                    <Loader2
                      className={cn(
                        "h-5 w-5",
                        r.state === "making" && "animate-spin",
                      )}
                    />
                  </div>
                )}
                <div className="truncate px-2 py-1 text-xs text-muted-foreground">
                  {r.label}
                </div>
              </div>
            ))}
          </div>
        )}
        {!big && (
          <form
            className="flex gap-2"
            onSubmit={async (e) => {
              e.preventDefault();
              const words = own.trim();
              if (!words) return;
              setOwnSaid(null);
              setDoing(true);
              try {
                setPhotos(
                  photoMap,
                  (await karaoke.singerRiffNew(name, words)).riffs,
                );
                setOwn("");
                (document.activeElement as HTMLElement | null)?.blur();
              } catch (err) {
                setOwnSaid((err as Error).message);
              } finally {
                setDoing(false);
              }
            }}
          >
            <input
              value={own}
              onChange={(e) => {
                setOwn(e.target.value);
                setOwnSaid(null);
              }}
              maxLength={300}
              placeholder="As a superhero, a pirate, a pop princess…"
              // type="search": no autofill bar over the keyboard on Android (see the name box)
              type="search"
              autoComplete="off"
              enterKeyHint="go"
              className="h-10 min-w-0 flex-1 appearance-none rounded-xl bg-stone-100 px-3 text-base outline-none placeholder:text-muted-foreground/70 [&::-webkit-search-cancel-button]:hidden"
            />
            <Button
              type="submit"
              size="sm"
              className="h-10 rounded-xl"
              disabled={doing || !own.trim()}
            >
              <Sparkles className="mr-1 h-4 w-4" /> Make
            </Button>
          </form>
        )}
        {!big && ownSaid && (
          <p className="-mt-1 text-xs text-muted-foreground">{ownSaid}</p>
        )}
      </DialogContent>
    </Dialog>
  );
}

function NamePicker({
  value,
  onChange,
  names,
  alwaysSuggest = false,
  autoFocus = false,
  max = SUGGEST,
  empty = "Name (optional)",
  limit = MAX_NAMES,
  onShow,
}: {
  value: string[];
  onChange: (v: string[]) => void;
  names: string[];
  /** Show tonight's names even before the box is touched (the dialog). */
  alwaysSuggest?: boolean;
  autoFocus?: boolean;
  /** At most this many of tonight's names (all of them that match once typing). */
  max?: number;
  /** The box's word while no name is in. */
  empty?: string;
  /** A chip's "Their songs" (the Singers card only). */
  onShow?: (name: string) => void;
  /** At most this many names: a song's singers; tonight's list has none (owner, 5 Dec: the 9th name vanished). */
  limit?: number;
}) {
  const [text, setText] = useState("");
  const [focused, setFocused] = useState(false);
  const add = (raw: string) => {
    const n = tidy(raw);
    if (!n || has(value, n) || value.length >= limit) return setText("");
    onChange([
      ...value,
      names.find((k) => k.toLowerCase() === n.toLowerCase()) ?? n,
    ]);
    setText("");
  };
  const q = tidy(text).toLowerCase();
  const suggestions = names
    .filter((n) => !has(value, n) && (!q || n.toLowerCase().includes(q)))
    .slice(0, q ? SUGGEST : max);
  const showSuggest = (alwaysSuggest || focused) && suggestions.length > 0;
  // A chip tapped keeps the typing box focused (so the list stays open and the keyboard up).
  const keep = (e: PointerEvent) => e.preventDefault();
  return (
    <div className="min-w-0 flex-1">
      <div className="flex min-w-0 flex-wrap items-center gap-1">
        {value.map((n) => (
          <NameChip
            key={n}
            name={n}
            onShow={onShow}
            onRemove={() => onChange(value.filter((x) => x !== n))}
          />
        ))}
        <input
          value={text}
          onChange={(e) =>
            e.target.value.includes(",")
              ? add(e.target.value.replace(/,/g, ""))
              : setText(e.target.value)
          }
          onFocus={() => setFocused(true)}
          onBlur={() => {
            setFocused(false);
            if (tidy(text)) add(text);
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              if (tidy(text)) add(text);
              else (e.target as HTMLInputElement).blur();
            } else if (e.key === "Backspace" && !text && value.length)
              onChange(value.slice(0, -1));
          }}
          autoFocus={autoFocus}
          maxLength={MAX}
          placeholder={value.length ? "+ another" : empty}
          // type="search", not text: on Android, Chromium puts its autofill bar (passwords, cards, addresses) over the
          // keyboard for a plain text box and never reads autoComplete for it; a search field doesn't get it
          // (owner, 28 Nov: "a pointless list of options like key, credit card"). Its looks stay a plain box's.
          type="search"
          autoComplete="off"
          autoCapitalize="words"
          enterKeyHint="done"
          className="min-w-[5.5rem] flex-1 appearance-none bg-transparent py-0.5 text-xs font-medium outline-none placeholder:font-normal placeholder:text-muted-foreground/70 sm:text-sm [&::-webkit-search-cancel-button]:hidden [&::-webkit-search-decoration]:hidden"
        />
      </div>
      {showSuggest && (
        <div className="mt-1.5 flex flex-wrap gap-1">
          {suggestions.map((n) => (
            <button
              key={n}
              type="button"
              onPointerDown={keep}
              onClick={() => add(n)}
              className="flex items-center gap-0.5 rounded-full px-2 py-0.5 text-xs text-muted-foreground ring-1 ring-stone-300/80 hover:text-foreground sm:text-sm"
            >
              <Plus className="h-3 w-3" />
              {n}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

/** Tonight's singers as chips, added before anyone sings (owner, 27 Nov); × takes one off. ``onChange`` gets the
 *  names added and removed. */
export function Roster({
  names,
  onChange,
  onShow,
}: {
  names: string[];
  onChange: (add: string[], remove: string[]) => void;
  /** A name's songs only in the queue. */
  onShow?: (name: string) => void;
}) {
  return (
    <div className="rounded-xl px-3 py-2 ring-1 ring-stone-200/70">
      <NamePicker
        value={names}
        names={[]}
        empty="Add a name"
        limit={Infinity}
        onShow={onShow}
        onChange={(next) =>
          onChange(
            next.filter((n) => !has(names, n)),
            names.filter((n) => !has(next, n)),
          )
        }
      />
    </div>
  );
}

let asker: ((title: string) => Promise<string[] | null>) | null = null;

/** Ask who sings a song about to be queued: the names ([] for nobody), or null if the person closed it (don't add). */
export const askSingers = (title: string): Promise<string[] | null> =>
  singerFor
    ? Promise.resolve([singerFor])
    : asker
      ? asker(title)
      : Promise.resolve(singersNow());

// The queue shows one singer's songs (Their songs): a song added meanwhile is theirs, unasked (owner, 28 Nov: "if I
// add a song while filtered for a person then they should be singer by default ... no need to show the ... modal").
let singerFor: string | null = null;
export const setSingerFor = (n: string | null) => {
  singerFor = n;
};

const remember = (v: string[]) => {
  try {
    localStorage.setItem(KEY, JSON.stringify(v));
    localStorage.removeItem(OLD_KEY);
  } catch {
    /* private mode: this page only */
  }
};

/** The one "Who's singing?" dialog askSingers opens (mounted once on the karaoke page). */
export function SingerAsk({ names }: { names: string[] }) {
  const [q, setQ] = useState<{
    title: string;
    done: (v: string[] | null) => void;
  } | null>(null);
  const [draft, setDraft] = useState<string[]>([]);
  useEffect(() => {
    asker = (title) =>
      new Promise((done) => {
        setDraft([]);
        setQ({ title, done });
      });
    return () => {
      asker = null;
    };
  }, []);
  const finish = (v: string[] | null) => {
    if (v) remember(v);
    q?.done(v);
    setQ(null);
  };
  return (
    <Dialog open={!!q} onOpenChange={(v) => !v && finish(null)}>
      <DialogContent
        className={cn(
          THEME_CLASS,
          "w-[calc(100vw-2rem)] max-w-md gap-3 p-4 sm:p-5",
        )}
      >
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2 text-base">
            <MicVocal className="h-4 w-4 text-muted-foreground" aria-hidden />{" "}
            Who's singing?
          </DialogTitle>
          <DialogDescription className="truncate text-xs sm:text-sm">
            {q?.title}
          </DialogDescription>
        </DialogHeader>
        <div className="rounded-xl px-3 py-2 ring-1 ring-stone-200/70">
          <NamePicker
            value={draft}
            onChange={setDraft}
            names={names}
            alwaysSuggest
          />
        </div>
        <div className="flex justify-end gap-2">
          <Button variant="ghost" size="sm" onClick={() => finish([])}>
            Nobody
          </Button>
          <Button
            size="sm"
            onClick={() => finish(draft)}
            data-testid="singers-add"
          >
            Add
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

export function SingerTag({
  singers,
  names = [],
  onChange,
}: {
  singers: string[];
  names?: string[];
  onChange?: (names: string[]) => void;
}) {
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState<string[]>(singers);
  const close = (save: boolean) => {
    setOpen(false);
    if (save && draft.join("\n") !== singers.join("\n")) onChange?.(draft);
  };
  const look = cn(
    "mr-0.5 flex max-w-[5.5rem] items-center gap-1 rounded-full px-1.5 py-0.5 text-xs sm:mr-1 sm:max-w-[8rem] sm:px-2 sm:py-1 sm:text-sm",
    singers.length
      ? "bg-primary/10 font-medium text-foreground"
      : "text-muted-foreground/70 hover:text-foreground",
  );
  const face = (
    <>
      <MicVocal className="h-3 w-3 shrink-0 sm:h-3.5 sm:w-3.5" aria-hidden />
      {singers.length > 0 && (
        <span className="truncate">{namesText(singers)}</span>
      )}
    </>
  );
  if (!onChange)
    return singers.length ? (
      <span className={look} title={namesText(singers)}>
        {face}
      </span>
    ) : null;
  return (
    <>
      <button
        type="button"
        onClick={() => {
          setDraft(singers);
          setOpen(true);
        }}
        aria-label={
          singers.length
            ? `Sung by ${namesText(singers)}: change`
            : "Who sings this?"
        }
        className={look}
      >
        {face}
      </button>
      <Dialog open={open} onOpenChange={(v) => !v && close(true)}>
        <DialogContent
          className={cn(
            THEME_CLASS,
            "w-[calc(100vw-2rem)] max-w-md gap-3 p-4 sm:p-5",
          )}
        >
          <DialogHeader>
            <DialogTitle className="text-base">Who's singing?</DialogTitle>
            <DialogDescription className="text-xs sm:text-sm">
              {singers.length ? namesText(singers) : "Nobody yet"}
            </DialogDescription>
          </DialogHeader>
          <div className="rounded-xl px-3 py-2 ring-1 ring-stone-200/70">
            <NamePicker
              value={draft}
              onChange={setDraft}
              names={names}
              alwaysSuggest
            />
          </div>
          <div className="flex justify-end gap-2">
            {draft.length > 0 && (
              <Button variant="ghost" size="sm" onClick={() => setDraft([])}>
                Nobody
              </Button>
            )}
            <Button size="sm" onClick={() => close(true)}>
              Done
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}
