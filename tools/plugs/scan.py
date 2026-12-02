"""Find smart plugs on the house network: HomeKit accessories (mDNS _hap._tcp), Tuya devices (their UDP
broadcasts on 6666/6667) and TP-Link Tapo/Kasa plugs (asked on udp 20002, and 9999 for older Kasa). Run as Windows Python on PC22 (WSL is NAT: it never sees the LAN's multicast or broadcasts).
room_service's POST /api/v1/plugs/scan runs it (plugs_api.py); by hand:

  py -3.12 scan.py [--seconds 6] [--from <this machine's LAN address>]

Prints one JSON object: {"homekit": [...], "tuya": [...], "tapo": [...], "problems": [...]}. Standard library only,
plus `cryptography` for Tuya 3.3 broadcasts and the Tapo question (Windows Python has it). Listens, asks mDNS once a
second, asks TP-Link's discovery twice (python-kasa's own question: an RSA public key the plug never uses here),
changes nothing.
"""

from __future__ import annotations

import argparse
import binascii
import ipaddress
import os
import hashlib
import json
import select
import socket
import struct
import time

MDNS = ("224.0.0.251", 5353)
HAP = "_hap._tcp.local"
TUYA_UDP_KEY = hashlib.md5(b"yGAdlopoPVldABfn").digest()
HAP_CATEGORIES = {"1": "other", "5": "lightbulb", "7": "outlet", "8": "switch", "2": "bridge"}


def _qname(name: str) -> bytes:
    return b"".join(bytes([len(p)]) + p.encode() for p in name.split(".")) + b"\x00"


def _query() -> bytes:
    # one PTR question, the QU bit set (answer unicast to us as well as to the group)
    return struct.pack(">HHHHHH", 0, 0, 1, 0, 0, 0) + _qname(HAP) + struct.pack(">HH", 12, 0x8001)


def _name(d: bytes, i: int) -> tuple[str, int]:
    parts, end, hops = [], None, 0
    while True:
        n = d[i]
        if n == 0:
            i += 1
            break
        if n & 0xC0 == 0xC0:
            if end is None:
                end = i + 2
            i = ((n & 0x3F) << 8) | d[i + 1]
            hops += 1
            if hops > 20:
                raise ValueError("name loop")
            continue
        parts.append(d[i + 1:i + 1 + n].decode("utf-8", "replace"))
        i += 1 + n
    return ".".join(parts), (end if end is not None else i)


def _records(d: bytes) -> list[tuple[str, int, bytes, int]]:
    """(name, type, rdata, offset of rdata) for every answer/authority/additional record."""
    _, _, qd, an, ns, ar = struct.unpack(">HHHHHH", d[:12])
    i = 12
    for _ in range(qd):
        _, i = _name(d, i)
        i += 4
    out = []
    for _ in range(an + ns + ar):
        nm, i = _name(d, i)
        t, _, _, ln = struct.unpack(">HHIH", d[i:i + 10])
        i += 10
        out.append((nm, t, d[i:i + ln], i))
        i += ln
    return out


def scan_homekit(sock: socket.socket, seconds: float, problems: list) -> list[dict]:
    ptr: set[str] = set()
    srv: dict[str, tuple[str, int]] = {}
    txt: dict[str, dict] = {}
    addr: dict[str, str] = {}
    seen_from: dict[str, str] = {}
    end, next_q = time.time() + seconds, 0.0
    while time.time() < end:
        if time.time() >= next_q:
            try:
                sock.sendto(_query(), MDNS)
            except OSError as e:
                problems.append(f"mDNS send: {e}")
                return []
            next_q = time.time() + 1.0
        r, _, _ = select.select([sock], [], [], 0.2)
        if not r:
            continue
        try:
            d, (ip, _) = sock.recvfrom(9000)
            recs = _records(d)
        except (OSError, ValueError, struct.error, IndexError):
            continue
        for nm, t, rd, off in recs:
            if t == 12 and nm.lower() == HAP:
                inst, _ = _name(d, off)
                ptr.add(inst)
                seen_from[inst] = ip
            elif t == 33:
                _, _, port = struct.unpack(">HHH", rd[:6])
                target, _ = _name(d, off + 6)
                srv[nm] = (target, port)
                seen_from.setdefault(nm, ip)
            elif t == 16:
                kv, j = {}, 0
                while j < len(rd):
                    n = rd[j]
                    s = rd[j + 1:j + 1 + n].decode("utf-8", "replace")
                    j += 1 + n
                    if "=" in s:
                        k, v = s.split("=", 1)
                        kv[k] = v
                txt[nm] = kv
            elif t == 1 and len(rd) == 4:
                addr[nm] = socket.inet_ntoa(rd)
    out = []
    for inst in sorted(ptr | {n for n in srv if n.lower().endswith(HAP)}):
        host, port = srv.get(inst, ("", 0))
        kv = txt.get(inst, {})
        out.append({"driver": "homekit", "name": inst[: -len(HAP) - 1] if inst.lower().endswith(HAP) else inst,
                    "device_id": kv.get("id"), "model": kv.get("md"),
                    "category": HAP_CATEGORIES.get(kv.get("ci", ""), kv.get("ci")),
                    "host": addr.get(host) or seen_from.get(inst), "port": port or None,
                    "paired": kv.get("sf") == "0" if "sf" in kv else None})
    return out


def _tuya_payload(d: bytes, port: int) -> dict | None:
    if len(d) < 28 or d[:4] != b"\x00\x00\x55\xaa":
        return {"_frame": d[:4].hex()}            # 3.5 (0x6699) and others: seen, not read
    body = d[20:-8]
    if port == 6667:
        try:
            from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        except ImportError:
            return {"_frame": "needs cryptography"}
        dec = Cipher(algorithms.AES(TUYA_UDP_KEY), modes.ECB()).decryptor()
        body = dec.update(body) + dec.finalize()
        body = body[: -body[-1]] if body and 0 < body[-1] <= 16 else body
    try:
        return json.loads(body.decode("utf-8", "replace").strip("\x00"))
    except ValueError:
        return None


def scan_tuya(socks: list[socket.socket], seconds: float) -> list[dict]:
    found: dict[str, dict] = {}
    end = time.time() + seconds
    while time.time() < end:
        r, _, _ = select.select(socks, [], [], 0.3)
        for s in r:
            try:
                d, (ip, _) = s.recvfrom(4096)
            except OSError:
                continue
            p = _tuya_payload(d, s.getsockname()[1]) or {}
            key = str(p.get("gwId") or ip)
            found[key] = {"driver": "tuya", "host": p.get("ip") or ip, "device_id": p.get("gwId"),
                          "version": p.get("version"), "product_key": p.get("productKey"),
                          "note": f"frame {p['_frame']}: not readable here" if "_frame" in p else None}
    return list(found.values())


def _tapo_query() -> bytes | None:
    """TP-Link's 20002 probe, as python-kasa sends it (kasa/discover.py _AesDiscoveryQuery)."""
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
    except ImportError:
        return None
    pem = rsa.generate_private_key(public_exponent=65537, key_size=2048).public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    body = json.dumps({"params": {"rsa_key": pem.decode()}}).encode()
    q = bytearray(struct.pack(">BBHHBBII", 2, 0, 1, len(body), 17, 0, int.from_bytes(os.urandom(4), "big"),
                              0x5A6B7C8D) + body)
    q[12:16] = binascii.crc32(q).to_bytes(4, "big")
    return bytes(q)


def _xor(b: bytes, decrypt: bool) -> bytes:
    k, out = 171, bytearray()
    for c in b:
        out.append(k ^ c)
        k = c if decrypt else k ^ c
    return bytes(out)


def scan_tapo(seconds: float, subnets: list[str], problems: list[str]) -> list[dict]:
    """Ask every Tapo/Kasa device: broadcast, then each address of the given /24s (the plugs' Wi-Fi may be another
    subnet the broadcast doesn't reach)."""
    q2 = _tapo_query()
    if q2 is None:
        problems.append("Tapo: needs cryptography in Windows Python")
    q1 = _xor(json.dumps({"system": {"get_sysinfo": {}}}).encode(), False)
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.bind(("", 0))
    targets = ["255.255.255.255"] + [str(h) for n in subnets for h in ipaddress.ip_network(n, strict=False).hosts()]
    found: dict[str, dict] = {}
    end, sent = time.time() + seconds, 0
    while time.time() < end:
        if sent < 2 and time.time() > end - seconds + sent * seconds / 3:
            for t in targets:
                try:
                    if q2:
                        s.sendto(q2, (t, 20002))
                    s.sendto(q1, (t, 9999))
                except OSError:
                    pass
            sent += 1
        r, _, _ = select.select([s], [], [], 0.2)
        if not r:
            continue
        try:
            d, (ip, port) = s.recvfrom(8192)
        except OSError:
            continue
        try:
            if port == 20002:
                res = json.loads(d[16:].decode("utf-8", "replace")).get("result") or {}
                found[ip] = {"driver": "tapo", "host": res.get("ip") or ip, "device_id": res.get("device_id"),
                             "model": res.get("device_model"), "kind": res.get("device_type"),
                             "mac": res.get("mac"), "note": None}
            elif port == 9999 and ip not in found:
                si = json.loads(_xor(d, True)).get("system", {}).get("get_sysinfo", {})
                found[ip] = {"driver": "tapo", "host": ip, "device_id": si.get("deviceId"), "model": si.get("model"),
                             "kind": si.get("mic_type") or si.get("type"), "mac": si.get("mac"),
                             "name": si.get("alias"), "note": None}
        except (ValueError, AttributeError):
            continue
    return list(found.values())


def lan_ip() -> str:
    """This machine's address on the house network: the one its default route leaves from (no packet is sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 9))
        return s.getsockname()[0]
    finally:
        s.close()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seconds", type=float, default=6.0)
    ap.add_argument("--from", dest="src", help="this machine's LAN address (default: the default route's)")
    ap.add_argument("--subnet", action="append", default=[],
                    help="another /24 to ask for Tapo plugs, address by address (repeat; the Tuya finds' are added)")
    a = ap.parse_args()
    src = a.src or lan_ip()
    problems: list[str] = []
    m = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    m.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        m.bind(("", 5353))
        m.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton(MDNS[0]) + socket.inet_aton(src))
    except OSError as e:                        # 5353 held without sharing: unicast answers (QU) still reach us
        problems.append(f"mDNS group not joined ({e}); unicast answers only")
        m.close()
        m = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        m.bind(("", 0))
    # out of the LAN adapter, not whichever Windows picks (on PC22 that was Tailscale's: no answers at all)
    m.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(src))
    tuya = []
    for port in (6666, 6667):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("", port))
            tuya.append(s)
        except OSError as e:
            problems.append(f"udp {port}: {e}")
    # mDNS first, then Tuya's broadcasts (each device every ~5 s, so at least 6 s of listening)
    hk = scan_homekit(m, a.seconds / 2, problems)
    ty = scan_tuya(tuya, max(6.0, a.seconds / 2)) if tuya else []
    nets = {str(ipaddress.ip_network(f"{x}/24", strict=False)) for x in
            [src, *a.subnet, *(f.get("host") for f in hk + ty)] if x and x.count(".") == 3}
    tp = scan_tapo(3.0, sorted(nets), problems)
    print(json.dumps({"from": src, "homekit": hk, "tuya": ty, "tapo": tp, "problems": problems}))


if __name__ == "__main__":
    main()
