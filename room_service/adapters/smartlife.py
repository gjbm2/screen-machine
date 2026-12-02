"""Get keys from Smart Life (docs/PLUGS.md §3.1): every Tuya plug's local key, without the Tuya developer site.

The Smart Life app's QR login, as Home Assistant's Tuya integration does it (tuya-device-sharing-sdk): the owner types
the app's User Code (Me › Settings › Account and Security › User Code), Light setup shows a QR code, the app scans it
and approves, and the room reads the account's devices once. The keys are kept in
~/.config/screen-machine/plugs/_tuya_keys.json (0600); the login is not kept. After that the plugs are worked locally
(TCP 6668), never through the cloud.
"""

from __future__ import annotations

import time

from . import plug_drivers

CLIENT_ID = "HA_3y9q4ak7g4ephrvke"      # the Tuya sharing SDK's client (Home Assistant's), the only one it serves
SCHEMA = "haauthorize"


class SmartLifeError(Exception):
    """str() is page words."""


def start(user_code: str) -> dict:
    from tuya_sharing import LoginControl
    r = LoginControl().qr_code(CLIENT_ID, SCHEMA, user_code)
    if not r.get("success"):
        raise SmartLifeError(f"Smart Life refused the User Code ({r.get('msg') or r.get('code')}): check it in the "
                             "app, Me › Settings › Account and Security › User Code")
    token = r["result"]["qrcode"]
    return {"token": token, "qr": f"tuyaSmart--qrLogin?token={token}"}


def poll(token: str, user_code: str) -> dict:
    from tuya_sharing import LoginControl, Manager
    ok, info = LoginControl().login_result(token, CLIENT_ID, user_code)
    if not ok:
        return {"done": False}
    m = Manager(CLIENT_ID, user_code, info["terminal_id"], info["endpoint"],
                {"t": info.get("t"), "uid": info.get("uid"), "expire_time": info.get("expire_time"),
                 "access_token": info.get("access_token"), "refresh_token": info.get("refresh_token")})
    try:
        m.update_device_cache()
    except Exception as x:
        raise SmartLifeError(f"Smart Life approved, but its device list didn't come ({x})") from x
    keys = dict(plug_drivers.tuya_keys())
    devices = []
    for d in m.device_map.values():
        if getattr(d, "local_key", None):
            keys[d.id] = {"local_key": d.local_key, "name": d.name, "product_name": getattr(d, "product_name", None),
                          "ip": getattr(d, "ip", None), "at": int(time.time())}
        devices.append({"device_id": d.id, "name": d.name, "product_name": getattr(d, "product_name", None),
                        "key": bool(getattr(d, "local_key", None))})
    plug_drivers.write_shared("tuya_keys", keys)
    try:
        m.unload()
    except Exception:
        pass
    return {"done": True, "devices": devices}
