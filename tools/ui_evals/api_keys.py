"""Settings › Apps & API keys in the real page (docs/API.md): make a key, see it once, see it listed, revoke it. On a
phone (390x844) and a desktop.

Drives the real page headless against the running app, which it can't change (look_only.py): the key calls are answered
here (``Keys``), so no key is ever made, and so is the page's own "who am I", as an admin, so the admin-only Settings
page shows. What a key may do is the server's: tests/unit/test_api_v1.py, scripts/check_api.py.

    ~/.venvs/sm-room/bin/python tools/ui_evals/api_keys.py
    ~/.venvs/sm-room/bin/python tools/ui_evals/api_keys.py --phone

Exit 1 if a step fails.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from look_only import look_only

ADMIN = {"accounts": True, "google_client_id": None, "signed_in": True, "email": "ui-eval@localhost",
         "name": "UI eval", "role": "admin", "can_unlock": False, "pin_set": False, "unlocked_until": None}


class Keys:
    """routes/auth/api.py's /auth/keys, as far as the page's list, make and revoke go."""

    def __init__(self):
        self.keys = {}

    def answer(self, method, path, body):
        """-> (status, the reply)."""
        extra, code = {}, 200
        if method == "POST" and path == "/api/auth/keys":
            kid, secret = f"eval{len(self.keys) + 1}", "madeUpSecret1234"
            self.keys[kid] = {
                "id": kid, "name": body["name"], "hint": f"smk_{kid}_…{secret[-4:]}", "state": "active",
                "scopes": body.get("scopes") or ["generate"], "destinations": body.get("destinations") or [],
                "private": bool(body.get("private")), "per_day": body.get("per_day", 100),
                "concurrent": body.get("concurrent", 3), "created_at": time.time(), "created_by": ADMIN["email"],
                "expires_at": None, "revoked_at": None, "rolled_at": None, "prev_until": None, "last_used_at": None,
                "last_used_ip": None, "uses": 0, "last_24h": 0}
            extra, code = {"key": self.keys[kid], "secret": f"smk_{kid}_{secret}"}, 201
        elif method == "DELETE" and path.rsplit("/", 1)[-1] in self.keys:
            key = self.keys[path.rsplit("/", 1)[-1]]
            key.update(state="revoked", revoked_at=time.time())
            extra = {"key": key}
        elif method != "GET":
            return 404, {"error": "not in this check"}
        return code, {"keys": list(self.keys.values()), "scopes": ["generate", "publish", "events"], "destinations": [],
                      **extra}


def run(p, url, phone):
    failures = []

    def check(name, ok):
        print(f"{'ok  ' if ok else 'FAIL'} [{'phone' if phone else 'desktop'}] {name}")
        if not ok:
            failures.append(name)
        return ok

    browser = p.chromium.launch()
    ctx = browser.new_context(**({"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True}
                                 if phone else {"viewport": {"width": 1280, "height": 900}}))
    look_only(ctx)
    page = ctx.new_page()
    keys = Keys()

    # over http the page calls the API at the .env address (the public IP: src/shared/http/client.ts), where it would
    # be an anonymous outsider; sent to this machine instead, its reads are this machine's
    def local(route):
        u = urlsplit(route.request.url)
        if u.path == "/api/auth/me":
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(ADMIN))
        if u.path.startswith("/api/auth/keys"):
            q = route.request
            code, reply = keys.answer(q.method, u.path, q.post_data_json if q.post_data else {})
            return route.fulfill(status=code, content_type="application/json", body=json.dumps(reply))
        if f"{u.scheme}://{u.netloc}" != url and u.path.startswith("/api/"):
            return route.fallback(url=url + u.path + (f"?{u.query}" if u.query else ""))
        return route.fallback()
    page.route("**/api/**", local)
    try:
        page.goto(f"{url}/settings#api")
        fold = page.get_by_test_id("settings-api")
        try:
            page.get_by_test_id("api-new-key").wait_for(timeout=20000)   # the page is lazy-loaded; #api opens the fold
        except Exception:
            pass
        if not check("the Apps & API keys fold is on Settings, open from #api", fold.count() == 1
                     and page.get_by_test_id("api-new-key").count() == 1):
            return failures
        page.get_by_test_id("api-new-key").click()
        name = f"ui-eval {'phone' if phone else 'desktop'} {time.strftime('%H:%M:%S')}"
        page.get_by_test_id("api-key-name").fill(name)
        page.get_by_test_id("api-key-save").click()
        fresh = page.get_by_test_id("api-secret")
        fresh.wait_for(timeout=10000)
        secret = fresh.input_value()
        made = secret.split("_")[1] if secret.startswith("smk_") else None
        check("the new key is shown once", bool(made))
        check("the page shows its address", page.get_by_test_id("api-base").inner_text().endswith("/api/v1"))
        check("it was asked for by its name", [k["name"] for k in keys.keys.values()] == [name])
        page.get_by_role("button", name="I've copied it").click()
        check("the key's secret is gone from the page", page.get_by_test_id("api-secret").count() == 0)
        card = page.get_by_test_id(f"api-key-{made}")
        check("the key is listed, by its hint", card.count() == 1 and secret[-4:] in card.inner_text())
        page.get_by_test_id(f"api-revoke-{made}").click()
        page.get_by_test_id(f"api-revoke-yes-{made}").click()
        card.wait_for(state="detached", timeout=10000)
        check("revoked, it leaves the list", card.count() == 0)
        check("it was revoked", keys.keys[made]["state"] == "revoked")
    except Exception as e:
        check(f"the page ran ({e.__class__.__name__}: {str(e)[:200]})", False)
    finally:
        browser.close()
    return failures


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:5000", help="this machine passes the sign-in gates")
    ap.add_argument("--phone", action="store_true")
    ap.add_argument("--desktop", action="store_true")
    args = ap.parse_args()
    which = [True] if args.phone else [False] if args.desktop else [True, False]
    failures = []
    with sync_playwright() as p:
        for phone in which:
            failures += run(p, args.url.rstrip("/"), phone)
    print("\nall passed" if not failures else f"\n{len(failures)} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
