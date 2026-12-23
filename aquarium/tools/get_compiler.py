"""Microsoft's C++ compiler and Windows SDK for building the Unreal plug-in, unpacked into the workspace.

No installer, no elevation, nothing registered on the machine: the packages come from Microsoft's own Visual Studio
manifest, each checked against the SHA-256 the manifest gives, laid out as Unreal's AutoSDK
(``UE_SDKS_ROOT``: HostWin64/Win64/VS2022/<version> and HostWin64/Win64/Windows Kits/10). Unreal 5.9 bans MSVC
14.44.0-14.44.35210. Microsoft's Build Tools licence covers the use.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.get_compiler
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from aquarium.tools.common import win, workspace

CHANNEL = "https://aka.ms/vs/17/release/channel"
VC = "microsoft.vc.14.44.17.14."
VC_PARTS = ["tools.hostx64.targetx64.base", "tools.hostx64.targetx64.res.base", "crt.headers.base", "crt.x64.desktop.base",
            "crt.x64.store.base", "crt.redist.x64.base", "asan.headers.base", "atl.headers.base", "atl.x64.base"]
SDK = "win11sdk_10.0.26100"
SDK_MSIS = ["Universal CRT Headers Libraries and Sources-x86_en-us.msi", "Windows SDK Desktop Headers x64-x86_en-us.msi",
            "Windows SDK Desktop Headers x86-x86_en-us.msi", "Windows SDK Desktop Libs x64-x86_en-us.msi",
            "Windows SDK OnecoreUap Headers x64-x86_en-us.msi", "Windows SDK OnecoreUap Headers x86-x86_en-us.msi",
            "Windows SDK Desktop Tools x64-x86_en-us.msi", "Windows SDK for Windows Store Apps Headers-x86_en-us.msi",
            "Windows SDK for Windows Store Apps Headers OnecoreUap-x86_en-us.msi",
            "Windows SDK for Windows Store Apps Libs-x86_en-us.msi", "Windows SDK for Windows Store Apps Tools-x86_en-us.msi"]
NETFX = "microsoft.net.4.8.sdk"         # Unreal's editor modules include mscoree.h


def get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "generic-client"}), timeout=120) as r:
        return r.read()


def fetch(payload: dict, to: Path) -> Path:
    f = to / payload["fileName"].replace("\\", "/").rsplit("/", 1)[-1]
    want = payload["sha256"].lower()
    if not (f.exists() and hashlib.sha256(f.read_bytes()).hexdigest() == want):
        data = get(payload["url"])
        if hashlib.sha256(data).hexdigest() != want:
            raise SystemExit(f"{f.name}: the download does not match Microsoft's checksum")
        f.write_bytes(data)
    return f


def main() -> None:
    tc = workspace() / "toolchain"
    dl, sdks = tc / "download", tc / "AutoSDK"
    dl.mkdir(parents=True, exist_ok=True)
    channel = json.loads(get(CHANNEL))
    item = next(i for i in channel["channelItems"] if i["id"] == "Microsoft.VisualStudio.Manifests.VisualStudio")
    pk: dict[str, dict] = {}
    for p in json.loads(get(item["payloads"][0]["url"]))["packages"]:
        if p.get("language", "en-US") in ("en-US", "neutral"):
            pk.setdefault(p["id"].lower(), p)
    ver = pk[VC + VC_PARTS[0]]["version"]
    if tuple(map(int, ver.split(".")[:3])) < (14, 44, 35211):
        raise SystemExit(f"MSVC {ver} is one Unreal bans")
    print("MSVC", ver, "Windows SDK", pk[SDK]["version"])

    msvc = sdks / "HostWin64" / "Win64" / "VS2022" / ver
    stage = tc / "stage"
    shutil.rmtree(stage, ignore_errors=True)
    with ThreadPoolExecutor(6) as ex:
        jobs = [x for part in VC_PARTS for x in pk[VC + part]["payloads"]]
        for f in ex.map(lambda x: fetch(x, dl), jobs):
            with zipfile.ZipFile(f) as z:
                for n in z.namelist():
                    if n.startswith("Contents/VC/") and not n.endswith("/") and ".." not in n:
                        out = stage / urllib.request.unquote(n)
                        out.parent.mkdir(parents=True, exist_ok=True)
                        out.write_bytes(z.read(n))
        shutil.rmtree(msvc, ignore_errors=True)
        msvc.parent.mkdir(parents=True, exist_ok=True)
        tools = next((stage / "Contents/VC/Tools/MSVC").iterdir())
        shutil.move(str(tools), str(msvc))
        red = stage / "Contents/VC/Redist/MSVC"
        if red.exists():
            shutil.move(str(next(red.iterdir())), str(msvc / "redist"))
        print("compiler unpacked")

        by_name = {p["fileName"].replace("\\", "/").rsplit("/", 1)[-1]: p for p in pk[SDK]["payloads"]}
        msis = list(ex.map(lambda n: fetch(by_name[n], dl), SDK_MSIS))
        cabs = {m.decode() for f in msis for m in re.findall(rb"[0-9a-f]{32}\.cab", f.read_bytes())}
        list(ex.map(lambda n: fetch(by_name[n], dl), sorted(c for c in cabs if c in by_name)))
        msis += [f for f in ex.map(lambda x: fetch(x, dl), pk[NETFX]["payloads"]) if f.suffix == ".msi"]
    out = tc / "sdk_stage"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    for f in msis:
        r = subprocess.run(["msiexec.exe", "/a", win(f), "/qn", "TARGETDIR=" + win(out)], cwd=str(dl), capture_output=True)
        print(f.name, "ok" if r.returncode == 0 else f"FAILED {r.returncode}")
    kits = sdks / "HostWin64" / "Win64" / "Windows Kits"
    shutil.rmtree(kits, ignore_errors=True)
    for found in out.rglob("Windows Kits"):
        shutil.copytree(found, kits, dirs_exist_ok=True)
    (kits / "NETFXSDK" / "4.8").rename(kits / "NETFXSDK" / "4.6.2")      # the only name Unreal looks for in an AutoSDK
    shutil.rmtree(stage, ignore_errors=True)
    shutil.rmtree(out, ignore_errors=True)
    need = [msvc / "bin/Hostx64/x64/cl.exe", msvc / "lib/x64/msvcrt.lib", msvc / "include/vector",
            *(next(iter(kits.glob(g)), kits / g) for g in ("10/Include/*/um/Windows.h", "10/Include/*/ucrt/stdio.h",
                                                            "10/Lib/*/um/x64/kernel32.Lib", "10/bin/*/x64/rc.exe", "NETFXSDK/*/Include/um/mscoree.h"))]
    missing = [str(p) for p in need if not p.exists()]
    if missing:
        raise SystemExit("missing: " + ", ".join(missing))
    (tc / "READY.txt").write_text(
        f"MSVC {ver}, Windows SDK {pk[SDK]['version']}, unpacked (aquarium/tools/get_compiler.py), not installed.\n"
        f"Set UE_SDKS_ROOT={win(sdks)} in the environment of Build.bat / RunUAT.bat\n"
        "(from WSL: env var plus WSLENV=UE_SDKS_ROOT, or `set UE_SDKS_ROOT=...&& call Build.bat ...` in cmd.exe /c).\n")
    print("ready:", sdks)


if __name__ == "__main__":
    main()
