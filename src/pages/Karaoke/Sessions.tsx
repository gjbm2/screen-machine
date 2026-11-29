// Saved karaoke sessions (owner, 29 Nov: "saved sessions / session crud so that we can flip between them"): each keeps
// its own queue and singers' names (routes/karaoke/store.py). The Singers card's button opens the list: tap one to
// switch to it, + New for an empty one, rename or delete each.
import { useState } from "react";
import { Check, Pencil, Plus, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { THEME_CLASS } from "@/pages/Room/theme";
import { karaoke, type KaraokeSession } from "@/shared/api/karaoke";

type Act = (fn: () => Promise<unknown>, ok?: string) => Promise<void>;

const when = (t?: number) =>
  t ? new Date(t * 1000).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" }) : "";

export function SessionsDialog({
  sessions,
  playing,
  act,
  onClose,
}: {
  sessions: KaraokeSession[];
  /** A song is on: switching stops it. */
  playing: boolean;
  act: Act;
  onClose: () => void;
}) {
  const [editing, setEditing] = useState<string | null>(null);
  const [name, setName] = useState("");

  const rename = (id: string) => {
    const n = name.trim();
    setEditing(null);
    if (n) void act(() => karaoke.session({ op: "rename", id, name: n }));
  };

  return (
    <Dialog open onOpenChange={(v) => !v && onClose()}>
      <DialogContent
        className={cn(THEME_CLASS, "flex max-h-[85vh] w-[calc(100vw-2rem)] max-w-md flex-col gap-3 overflow-hidden p-4 sm:p-5")}
      >
        <DialogHeader className="pr-6">
          <DialogTitle>Sessions</DialogTitle>
          <DialogDescription>Each keeps its own queue and singers.</DialogDescription>
        </DialogHeader>
        <Button
          className="h-11 rounded-xl"
          onClick={() => {
            if (playing && !window.confirm("Start a new session? The song on now stops.")) return;
            void act(() => karaoke.session({ op: "new" }), "New session").then(onClose);
          }}
        >
          <Plus className="mr-1 h-4 w-4" /> New session
        </Button>
        <ul className="min-w-0 space-y-1.5 overflow-y-auto">
          {sessions.map((s) => (
            <li
              key={s.id}
              className={cn(
                "flex items-center gap-2 rounded-xl border px-3 py-2",
                s.on ? "border-primary/50 bg-primary/5" : "border-border",
              )}
            >
              {editing === s.id ? (
                <form
                  className="flex flex-1 items-center gap-2"
                  onSubmit={(e) => {
                    e.preventDefault();
                    rename(s.id);
                  }}
                >
                  <Input autoFocus value={name} maxLength={40} onChange={(e) => setName(e.target.value)} className="h-9" />
                  <Button type="submit" size="sm" variant="ghost" className="h-9 px-2" aria-label="Save name">
                    <Check className="h-4 w-4" />
                  </Button>
                </form>
              ) : (
                <button
                  type="button"
                  className="min-w-0 flex-1 text-left"
                  disabled={s.on}
                  onClick={() => {
                    if (playing && !window.confirm(`Switch to ${s.name}? The song on now stops.`)) return;
                    void act(() => karaoke.session({ op: "switch", id: s.id }), s.name).then(onClose);
                  }}
                >
                  <div className="truncate font-medium">
                    {s.name}
                    {s.on && <span className="ml-2 text-xs font-normal text-primary">on now</span>}
                  </div>
                  <div className="text-xs text-muted-foreground">
                    {s.songs} {s.songs === 1 ? "song" : "songs"} · {s.singers} {s.singers === 1 ? "singer" : "singers"}
                    {!s.on && s.updated_at ? ` · ${when(s.updated_at)}` : ""}
                  </div>
                </button>
              )}
              {editing !== s.id && (
                <>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="h-9 px-2 text-muted-foreground"
                    aria-label={`Rename ${s.name}`}
                    onClick={() => {
                      setName(s.name);
                      setEditing(s.id);
                    }}
                  >
                    <Pencil className="h-4 w-4" />
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="h-9 px-2 text-muted-foreground"
                    aria-label={`Delete ${s.name}`}
                    onClick={() =>
                      window.confirm(`Delete ${s.name}? Its queue and names go (the songs stay in the library).`) &&
                      void act(() => karaoke.session({ op: "delete", id: s.id }), "Deleted")
                    }
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </>
              )}
            </li>
          ))}
        </ul>
      </DialogContent>
    </Dialog>
  );
}
