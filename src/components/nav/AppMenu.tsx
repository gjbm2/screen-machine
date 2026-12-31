// The app's one menu, on every page (the generator, Schedules, Room, Music, Lights setup, Settings): navigation and
// read-only status only, never a control (each switch lives once, on its page, next to what it changes). In order:
//   You         who is signed in (Google; docs/ACCOUNTS.md), only once the deployment has sign-in set up
//   Go to       Room · Music · Lights setup · Generator · Schedules · Settings ("Here" marks this page; Room, Music
//               and Lights only while the room answers; beside the heading, which room, while one has its own modes; Schedules, Settings, Tools and Developer for admins only)
//   <this page> whatever the page passes as children (the Room page: its connection, last mode change, activity log)
//   Screens     folded ("7 screens"): each screen's live badge and its Room, Generator, Schedule and TV page links, and on
//               a computer its Windows screensaver (a download: tools/screensaver/)
//   Tools       LAN only, each in a new tab: the scene library, the DSP monitor (never Spectre: owner, it is not reachable from this app)
//   Developer   folded: the page's technical extras (`dev`), then the developer pages
// Links are AppLinks (inside the app: no reload, the dock and the socket stay), and a tap closes the menu.

import type { ReactNode } from "react";
import { CalendarClock, Download, ExternalLink, Film, Lightbulb, Mic2, Music, Settings, SlidersHorizontal, Sparkles } from "lucide-react";
import { cn } from "@/lib/utils";
import { useDeployment } from "@/hooks/useDeployment";
import { usePublishDestinations } from "@/hooks/usePublishDestinations";
import { Unroll } from "@/pages/Room/bits";
import { SidePanel } from "@/pages/Room/overlays";
import { RoomThemeStyle } from "@/pages/Room/theme";
import { liveStateOf, useRoomLink } from "@/components/room/roomLink";
import { RoomSelect } from "@/components/room/RoomSelect";
import { modeIcon } from "@/pages/Room/modeIcons";
import type { ModeDef } from "@/pages/Room/types";
import { modeLabel } from "@/pages/Room/words";
import { AppLink } from "./AppLink";
import { useRoomGlance } from "./useRoomGlance";
import { AccountRow } from "@/components/auth/AccountRow";
import { apiUrl } from "@/shared/http/client";
import { atLeast, useViewer } from "@/shared/auth/viewer";
import {
  DEV_LINKS,
  displayUrl,
  generatorUrl,
  karaokePageUrl,
  lightsPageUrl,
  musicPageUrl,
  roomPageUrl,
  schedulerUrl,
  settingsUrl,
  TOOL_LINKS,
  type AppPage,
} from "./appNav";

function NavRow({
  href,
  icon,
  label,
  hint,
  current,
  newTab,
  onGo,
  testId,
}: {
  href: string;
  icon?: ReactNode;
  label: string;
  hint?: ReactNode;
  current?: boolean;
  newTab?: boolean;
  onGo: () => void;
  testId?: string;
}) {
  return (
    <AppLink
      href={href}
      newTab={newTab}
      onClick={onGo}
      aria-current={current ? "page" : undefined}
      data-testid={testId}
      className={cn(
        "flex min-h-12 items-center gap-3 rounded-xl px-3 py-2 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        current ? "bg-teal-50 text-teal-900" : "hover:bg-stone-100",
      )}
    >
      {icon && (
        <span className={cn("grid h-9 w-9 shrink-0 place-items-center rounded-full", current ? "bg-teal-100 text-teal-800" : "bg-stone-100 text-stone-600")}>
          {icon}
        </span>
      )}
      <span className="min-w-0 flex-1">
        <span className="block text-base font-semibold leading-snug">{label}</span>
        {hint && <span className="flex min-w-0 items-center gap-1 text-sm leading-snug text-muted-foreground">{hint}</span>}
      </span>
      {current ? (
        <span className="shrink-0 rounded-full bg-teal-700 px-2 py-0.5 text-xs font-semibold text-white">Here</span>
      ) : newTab ? (
        <ExternalLink className="h-4 w-4 shrink-0 text-stone-400" aria-hidden />
      ) : null}
    </AppLink>
  );
}

function Chip({ href, children, newTab, small, onGo }: { href: string; children: ReactNode; newTab?: boolean; small?: boolean; onGo: () => void }) {
  return (
    <AppLink
      href={href}
      newTab={newTab}
      onClick={onGo}
      className={cn(
        "inline-flex items-center gap-1 rounded-full border border-stone-200 bg-white font-medium text-stone-700 hover:bg-stone-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        small ? "h-8 px-2.5 text-[13px] text-stone-500" : "h-9 px-3 text-[14px]",
      )}
    >
      {children}
      {newTab && <ExternalLink className="h-3 w-3 shrink-0 text-stone-400" aria-hidden />}
    </AppLink>
  );
}

/** The Windows screensaver showing this screen (routes/screensaver.py): a file to save, so a plain link, not an AppLink. */
function ScreensaverChip({ screen, onGo }: { screen: string; onGo: () => void }) {
  const q = new URLSearchParams({ screen, origin: window.location.origin });
  return (
    <a
      href={apiUrl(`/screensaver/download?${q}`)}
      download="ScreenMachine-screensaver.exe"
      onClick={onGo}
      title="Shows this screen on a Windows PC when it's idle"
      className="inline-flex h-8 items-center gap-1 rounded-full border border-stone-200 bg-white px-2.5 text-[13px] font-medium text-stone-500 hover:bg-stone-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      <Download className="h-3 w-3 shrink-0 text-stone-400" aria-hidden />
      Windows screensaver
    </a>
  );
}

// phones and tablets can't run it (an iPad says it is a Mac with a touch screen)
const ON_A_COMPUTER =
  typeof navigator !== "undefined" &&
  !/Android|iPhone|iPad|Mobile/i.test(navigator.userAgent) &&
  !(/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);

function Heading({ children }: { children: ReactNode }) {
  return <h3 className="px-1 text-sm font-semibold text-muted-foreground">{children}</h3>;
}

/** The Room row's words: the mode the room is in, with its icon ("Party · live"), else what the page is for. Read-only
 *  (the menu is navigation and status; the mode is changed in the header's mode menu or on the Room page). */
function RoomHint() {
  const g = useRoomGlance();
  if (!g.current) return <>Modes, screens, lights and music</>;
  const def = g.modes?.[g.current] as (ModeDef & { icon?: unknown }) | undefined;
  const Icon = modeIcon(g.current, def);
  return (
    <>
      <Icon className="h-4 w-4 shrink-0" aria-hidden />
      <span className="truncate">
        {def?.label || modeLabel(g.current, g.modes)}
        {g.target ? ` · switching to ${modeLabel(g.target, g.modes)}` : g.liveMode ? " · live" : ""}
      </span>
    </>
  );
}

export function AppMenu({
  open,
  onOpenChange,
  current,
  pageTitle,
  children,
  dev,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  current: AppPage;
  /** The heading over this page's own section (children). */
  pageTitle?: string;
  children?: ReactNode;
  /** This page's technical extras, at the top of the folded Developer section (e.g. the room service address). */
  dev?: ReactNode;
}) {
  return (
    <>
      <RoomThemeStyle />
      <SidePanel open={open} onOpenChange={onOpenChange} title="Menu" description="Screen Machine" testId="app-menu">
        <MenuBody current={current} pageTitle={pageTitle} dev={dev} close={() => onOpenChange(false)}>
          {children}
        </MenuBody>
      </SidePanel>
    </>
  );
}

/** Mounted only while the menu is open, so a closed menu costs no requests. */
function MenuBody({
  current,
  pageTitle,
  children,
  dev,
  close,
}: {
  current: AppPage;
  pageTitle?: string;
  children?: ReactNode;
  dev?: ReactNode;
  close: () => void;
}) {
  const room = useRoomLink();
  // The Lights row's hint: the site's own words (manifest wording.lights_menu, when /api/deployment gives them), else generic.
  const { deployment } = useDeployment();
  const lightsHint = deployment?.wording?.lights_menu || "Lights and appliances";
  const { destinationsWithBuckets } = usePublishDestinations();
  const screens = destinationsWithBuckets.filter((d) => d.id !== "_recent");
  const roomScreens = room.status?.screens ?? {};
  const admin = atLeast(useViewer(), "admin");
  const liveCount = screens.filter((d) => liveStateOf(roomScreens[d.id]) === "live").length;

  return (
    <div className="space-y-5">
      <AccountRow />
      <nav aria-label="Go to" className="space-y-1 border-b border-stone-200/80 pb-4">
        <div className="flex items-center justify-between gap-2">
          <Heading>Go to</Heading>
          <RoomSelect align="end" className="-my-2 px-1 text-[15px]" />
        </div>
        {(room.onLan || current === "room") && (
          <NavRow href={roomPageUrl()} icon={<SlidersHorizontal className="h-5 w-5" />} label="Room" hint={<RoomHint />} current={current === "room"} onGo={close} />
        )}
        {(room.onLan || current === "music") && (
          <NavRow href={musicPageUrl()} icon={<Music className="h-5 w-5" />} label="Music" hint="Pieces, playlists, recordings" current={current === "music"} onGo={close} />
        )}
        {(room.onLan || current === "lights") && (
          <NavRow href={lightsPageUrl()} icon={<Lightbulb className="h-5 w-5" />} label="Lights" hint={lightsHint} current={current === "lights"} onGo={close} testId="menu-lights" />
        )}
        {(deployment?.capabilities?.karaoke === true || current === "karaoke") && (
          <NavRow href={karaokePageUrl()} icon={<Mic2 className="h-5 w-5" />} label="Karaoke" hint="Songs, the queue and the player" current={current === "karaoke"} onGo={close} />
        )}
        <NavRow href={generatorUrl()} icon={<Sparkles className="h-5 w-5" />} label="Generator" hint="Make art for each screen" current={current === "generator"} onGo={close} />
        {admin && (
          <NavRow href={schedulerUrl()} icon={<CalendarClock className="h-5 w-5" />} label="Schedules" hint="What each screen does through the day" current={current === "scheduler"} onGo={close} />
        )}
        {admin && (
          <NavRow href="/transitions" icon={<Film className="h-5 w-5" />} label="Transitions" hint="Watch and score the screens' transitions" current={false} onGo={close} testId="menu-transitions" />
        )}
        {admin && (
          <NavRow href={settingsUrl()} icon={<Settings className="h-5 w-5" />} label="Settings" hint="Things you set once in a while" current={current === "settings"} onGo={close} testId="menu-settings" />
        )}
      </nav>

      {children && (
        <div className="space-y-3 border-b border-stone-200/80 pb-4">
          {pageTitle && <Heading>{pageTitle}</Heading>}
          {children}
        </div>
      )}

      {screens.length > 0 && (
        <nav aria-label="Screens" className="border-b border-stone-200/80 pb-3">
          <Unroll
            title="Screens"
            hint={`${screens.length} screen${screens.length === 1 ? "" : "s"}${liveCount ? ` · ${liveCount} live` : ""}`}
            testId="app-menu-screens"
          >
            <ul className="space-y-2 pb-1">
              {screens.map((d) => {
                const rs = roomScreens[d.id];
                const ls = liveStateOf(rs);
                return (
                  <li key={d.id} className="rounded-xl border border-stone-200/80 bg-white px-3 py-2" data-testid={`app-menu-screen-${d.id}`}>
                    <div className="flex items-center gap-2">
                      <span className="min-w-0 flex-1 truncate text-[15px] font-semibold">{d.name || d.id}</span>
                      {ls === "live" && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-red-600 px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-white">
                          <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-white motion-safe:animate-pulse" /> Live
                        </span>
                      )}
                    </div>
                    <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                      {rs && room.onLan && (
                        <Chip href={roomPageUrl(d.id)} onGo={close}>
                          Room
                        </Chip>
                      )}
                      <Chip href={generatorUrl(d.id)} onGo={close}>
                        Generator
                      </Chip>
                      {admin && (
                        <Chip href={schedulerUrl(d.id)} onGo={close}>
                          Schedule
                        </Chip>
                      )}
                      {/* what the TV itself loads: small, in a new tab, so a phone doesn't open it by accident */}
                      <Chip href={displayUrl(d.id)} newTab small onGo={close}>
                        TV page
                      </Chip>
                      {ON_A_COMPUTER && <ScreensaverChip screen={d.id} onGo={close} />}
                    </div>
                  </li>
                );
              })}
            </ul>
          </Unroll>
        </nav>
      )}

      {room.onLan && admin && (
        <nav aria-label="Tools" className="space-y-1 border-b border-stone-200/80 pb-4">
          <Heading>Tools</Heading>
          {TOOL_LINKS.map((l) => (
            <NavRow key={l.label} href={l.href()} label={l.label} hint={l.hint} newTab onGo={close} />
          ))}
        </nav>
      )}

      {admin && <Unroll title="Developer" hint="technical details and raw data" testId="app-menu-dev">
        {dev && <div className="space-y-3 pb-3">{dev}</div>}
        <ul className="space-y-1 pb-2">
          {DEV_LINKS.filter((l) => !l.lan || room.onLan).map((l) => (
            <li key={l.label}>
              <a
                href={l.href()}
                target="_blank"
                rel="noopener noreferrer"
                onClick={close}
                className="flex min-h-11 items-center justify-between gap-2 rounded-xl px-3 text-[15px] hover:bg-stone-100"
              >
                {l.label}
                <ExternalLink className="h-4 w-4 shrink-0 text-stone-400" aria-hidden />
              </a>
            </li>
          ))}
        </ul>
      </Unroll>}
    </div>
  );
}
