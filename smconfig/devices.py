"""Only a real service can reach a real device (owner, 23 Dec 2026).

The app's code reaches plugs, lights, blinds, TVs, speakers and the live services only in a process that says it is a
real one. Every other process that imports smconfig (a script, a probe, a shell one-liner, an import of a service's
class) is refused: a connection or a packet to the house network, to the house's own public address, or to a live service's
port on this machine, and ssh to anywhere, raise ``RealDeviceRefused``. The internet and this machine's other ports are
not touched. Tests are cut off altogether (smconfig/isolate.py), whatever this says; here a test is only kept from
signalling a live service, which that can't do.

A service or a tool made for the real house says so as the first thing in its ``if __name__ == "__main__":`` block,
never at import:

    import smconfig.devices
    smconfig.devices.real("room_service")

The processes it starts are real too (the environment carries it).
"""
from __future__ import annotations

import ipaddress
import os
import sys

from . import isolate

ENV = "SM_REAL_DEVICES"
_hooked = False
_real = False                      # settled once, by real() or from the environment: the hook runs often
_ports: frozenset[int] | None = None
_hosts: frozenset[str] | None = None
REMOTE = ("ssh", "scp", "sftp", "sshpass", "rsync")


class RealDeviceRefused(PermissionError):
    """This process isn't a real service, so it can't touch the house."""


def real(who: str) -> None:
    """This process is a real service (or a tool for the real house): it may reach devices. No effect in a test."""
    global _real
    if not isolate.isolated() and not isolate.testing():
        os.environ[ENV] = who
        _real = True


def allowed() -> bool:
    return bool(os.environ.get(ENV)) and not isolate.isolated() and not isolate.testing()


def _live_ports() -> frozenset[int]:
    global _ports
    if _ports is None:
        _ports = frozenset()             # while it is being read
        try:
            import smconfig
            _ports = frozenset(int(p) for p in smconfig.deployment().ports.values() if p)
        except Exception:                # no deployment chosen: nothing here names a live service
            _ports = None
            return frozenset()
    return _ports


def _site_hosts() -> frozenset[str]:
    """The house's own public names and addresses (.env): the internet's way back to the live app."""
    global _hosts
    if _hosts is None:
        _hosts = frozenset()             # while it is being read
        import smconfig
        from urllib.parse import urlsplit
        urls = [smconfig.env(k) for k in ("VITE_API_URL", "VITE_WS_HOST", "VITE_URL", "VITE_APP_LAN_URL")]
        _hosts = frozenset(h for h in (urlsplit(u).hostname for u in urls if u) if h)
    return _hosts


def _program(args) -> str:
    argv = args[1]
    first = argv.split()[:1] if isinstance(argv, str) else list(argv)[:1]
    return os.path.basename(os.fsdecode(args[0] or (first[0] if first else "")))


def _anothers(pid: int) -> bool:
    """Is this process outside the test's own user namespace (a live service)? Its namespaces can't be read."""
    if pid == -1:
        return True
    try:
        os.stat(f"/proc/{abs(pid)}/ns/net")
    except PermissionError:
        return True
    except OSError:
        pass                             # gone: the kernel says so itself
    return False


def _refused(address) -> bool:
    if not isinstance(address, tuple) or len(address) < 2 or not isinstance(address[0], str):
        return False                     # a unix socket
    host, port = address[0], address[1]
    if host in _site_hosts():
        return True
    try:
        ip = ipaddress.ip_address(host.split("%")[0] or "0.0.0.0")
    except ValueError:
        if host == "<broadcast>":
            return True
        if host != "localhost":
            return False                 # a name: the connection it leads to is made by address, or by the C resolver
        ip = ipaddress.ip_address("127.0.0.1")
    if ip.is_loopback or ip.is_unspecified:
        return port in _live_ports()
    return ip.is_private or ip.is_link_local or ip.is_multicast


def _audit(event: str, args) -> None:
    if event in ("os.kill", "os.killpg"):
        if args[1] and args[0] and isolate.isolated() and _anothers(args[0]):
            raise RealDeviceRefused(f"process {args[0]} is not this test's to signal")
        return
    if not _real and event == "subprocess.Popen" and not isolate.isolated() and _program(args) in REMOTE:
        raise RealDeviceRefused(f"{_program(args)} leads to the real house, and this process is not a real service "
                                "(smconfig/devices.py)")
    if not _real and event in ("socket.connect", "socket.sendto", "socket.sendmsg") \
            and not isolate.isolated() and _refused(args[1]):
        raise RealDeviceRefused(
            f"{args[1][0]}:{args[1][1]} is the real house, and this process is not a real service. A test must use a "
            "fake; a tool made for the house calls smconfig.devices.real(\"its name\") first (smconfig/devices.py)")


def guard() -> None:
    """Called once by smconfig's own import. Audit hooks can't be removed."""
    global _hooked, _real
    if not _hooked:
        _hooked = True
        _real = allowed()                # started by a real service
        sys.addaudithook(_audit)
