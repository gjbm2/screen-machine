"""Tests can't reach the house (owner, 23 Dec 2026: "it should NEVER be possible for testing to control real devices").

``isolate()`` cuts this process, and every process it starts in any language, off from everything real, in the kernel
(Linux user, network and mount namespaces), so nothing depends on a test remembering to fake a device:

  network      its own empty loopback: no LAN, no internet, and none of the live services' ports on 127.0.0.1
  secrets      ~/.config/screen-machine is empty: no plug, Hue, Dot. or TV credential can even be read
  state        ~/.local/state/screen-machine is empty and thrown away
  the repo     what the running services reload or serve is read-only: deployments/, output/, config/, the schedules,
               the renderer's plug-ins, the aquarium's scenes, dist/, public/; logs/ is empty; .env is blank
  his data     recordings, the MIDI library, models and renders, and the Windows disks are read-only
  ssh          ~/.ssh is empty: no key, and no way into a connection that is already open (it is a file, not a port)
  Windows      no .exe can be started (WSL interop)
  services     the live GNU screen sessions can't be seen
  the desktop  X, PulseAudio, the user's own services and Docker can't be asked
  sound, USB   /dev/snd and /dev/bus/usb are empty
  GPUs         hidden, unless SM_GPU_TESTS=1 (tests that draw are asked for by name)

It can't be undone from inside. If the machine can't do it, it raises: a test run that can't be isolated doesn't run.

Who calls it: smconfig itself, the moment it is imported in a pytest process (so a new suite is covered without doing
anything), and each conftest.py first, because it must happen before any library starts a thread. Anything else that
runs the app's code to check it calls it as its first line (room_service/tests/golden_probe.py). The other half,
for code run outside a test, is smconfig/devices.py.

Standard library only, and it imports nothing from smconfig: it runs before everything.
"""
from __future__ import annotations

import ctypes
import fcntl
import os
import socket
import struct
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MARK = "SM_ISOLATED"                 # the network namespace this was done in; worth nothing in any other
READ_ONLY = ("deployments", "output", "config", "routes/scheduler", "stream_service/plugins", "aquarium/scene", "dist", "public")
READ_ONLY_OUTSIDE = ("~/.local/share/screen-machine", "~/.cache/screen-machine", "/mnt/c", "/mnt/d")
EMPTY = (str(REPO / "logs"), "~/.config/screen-machine", "~/.local/state/screen-machine", "/run/WSL", "/run/screen", "/var/run/screen",
         "/dev/snd", "/dev/bus/usb", "~/.ssh", "/mnt/wslg", f"/run/user/{os.getuid()}", "/tmp/.X11-unix")
BLANK = (str(REPO / ".env"), str(REPO / "media-server/local-scripts/.env"), "/run/docker.sock")
GPUS = ("/dev/dxg", "/dev/nvidia0", "/dev/nvidia1", "/dev/nvidiactl")
MS_RDONLY, MS_NOSUID, MS_NODEV, MS_REMOUNT, MS_BIND, MS_REC, MS_PRIVATE = 1, 2, 4, 32, 4096, 16384, 1 << 18


class NotIsolated(RuntimeError):
    """This process could not be cut off from the house, so it must not go on."""


def _netns() -> str:
    return str(os.stat("/proc/self/ns/net").st_ino)


def isolated() -> bool:
    """Is this process (or the one that started it) cut off?"""
    try:
        return os.environ.get(MARK) == _netns()
    except OSError:
        return False


def testing() -> bool:
    """Is this a pytest process?"""
    return "_pytest" in sys.modules or "pytest" in sys.modules


def _mount(src: str, dst: str, kind: str | None, flags: int, data: str | None = None) -> None:
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.mount(src.encode(), dst.encode(), kind.encode() if kind else None, ctypes.c_ulong(flags),
                  data.encode() if data else None):
        n = ctypes.get_errno()
        raise OSError(n, f"mount {dst}: {os.strerror(n)}")


def _read_only(path: str) -> None:
    _mount(path, path, None, MS_BIND | MS_REC)
    st = os.statvfs(path).f_flag         # what the outer mount already forbids must stay forbidden in a remount
    keep = (MS_NOSUID if st & os.ST_NOSUID else 0) | (MS_NODEV if st & getattr(os, "ST_NODEV", 4) else 0)
    _mount(path, path, None, MS_REMOUNT | MS_BIND | MS_RDONLY | keep)


def isolate() -> None:
    if isolated():
        return
    try:
        uid, gid = os.getuid(), os.getgid()
        os.unshare(os.CLONE_NEWUSER | os.CLONE_NEWNET | os.CLONE_NEWNS)
        Path("/proc/self/setgroups").write_text("deny")
        Path("/proc/self/uid_map").write_text(f"{uid} {uid} 1")
        Path("/proc/self/gid_map").write_text(f"{gid} {gid} 1")
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:         # loopback up
            fcntl.ioctl(s, 0x8914, struct.pack("16sH14x", b"lo", 0x1 | 0x40))
        _mount("none", "/", None, MS_REC | MS_PRIVATE)                      # nothing below leaks back out
        for d in READ_ONLY:
            if (REPO / d).is_dir():
                _read_only(str((REPO / d).resolve()))
        for d in READ_ONLY_OUTSIDE:
            p = os.path.realpath(os.path.expanduser(d))
            if os.path.isdir(p):
                _read_only(p)
        done = set()
        for d in EMPTY:
            p = os.path.realpath(os.path.expanduser(d))
            if p not in done and os.path.isdir(p):
                done.add(p)
                shared = p.startswith(("/dev/", "/run/WSL", "/run/screen"))
                _mount("tmpfs", p, "tmpfs", MS_NOSUID | MS_NODEV, "mode=0777" if shared else "mode=0700")
        for f in BLANK:
            if os.path.exists(f):
                _mount("/dev/null", os.path.realpath(f), None, MS_BIND)
        if os.environ.get("SM_GPU_TESTS") != "1":
            for g in GPUS:
                if os.path.exists(g):
                    _mount("/dev/null", g, None, MS_BIND)
    except (OSError, AttributeError) as e:
        raise NotIsolated(
            f"tests may only run cut off from the house, and this process can't be: {e}. If a library has already "
            "started a thread, call smconfig.isolate.isolate() earlier (first thing in the suite's conftest.py)") from e
    os.environ.pop("WSL_INTEROP", None)
    os.environ.pop("SM_REAL_DEVICES", None)
    os.environ[MARK] = _netns()
    tempfile.tempdir = None
