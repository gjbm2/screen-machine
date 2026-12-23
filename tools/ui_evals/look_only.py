"""The browser checks may look at the running app and change nothing in it (owner, 23 Dec: "it should NEVER be possible
for testing to control real devices"). Every check here calls ``look_only`` on its browser context before its first page.

- A request that isn't GET, HEAD or OPTIONS never leaves the browser, whatever its address.
- No WebSocket reaches a server: the page's socket opens, hears nothing, and what the page sends goes nowhere.
  (Never ``ws.close()`` in that handler: with Playwright's sync API it hangs the check.)

A check that needs an answer to a write gives it itself, with ``page.route`` and ``route.fulfill`` (a page's own routes
are asked before these). There, let a request go on with ``route.fallback()``, never ``route.continue_()``, which
would send it straight out past these. Calls made outside a page (``page.request``, ``requests``) aren't covered: only
read with them.
"""
from __future__ import annotations

import re

from playwright.sync_api import BrowserContext, Route

READS = ("GET", "HEAD", "OPTIONS")
ANY = re.compile("")


def look_only(ctx: BrowserContext) -> list[str]:
    """-> the writes the page tried, as "METHOD url", added to as they happen."""
    tried: list[str] = []

    def gate(route: Route) -> None:
        q = route.request
        if q.method in READS:
            route.continue_()
        else:
            tried.append(f"{q.method} {q.url}")
            route.abort()

    ctx.route(ANY, gate)
    ctx.route_web_socket(ANY, lambda ws: None)       # nobody calls ws.connect_to_server()
    return tried
