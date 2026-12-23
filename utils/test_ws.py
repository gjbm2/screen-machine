"""Put a 3 s overlay on the deployment's first live screen, by hand:  python -m utils.test_ws   (not a pytest test: it
used to do this whenever it was imported, so a bare pytest cleared a real TV's overlays)."""
import asyncio
import json
import websockets

import smconfig

async def send_overlay():
    uri = f"ws://localhost:{smconfig.port('overlay_ws')}"  # the deployment's overlay WebSocket
    async with websockets.connect(uri) as websocket:
        message = {
            "screens": smconfig.live_screens()[:1],
            "htmlFile": "/overlays/overlay_alert.html",
            "duration": 3000,
            "position": "bottom-center",
            "clear": True
        }
        await websocket.send(json.dumps(message))
        print("✅ Test message sent to WebSocket server.")


if __name__ == "__main__":
    import smconfig.devices
    smconfig.devices.real("utils.test_ws")
    asyncio.run(send_overlay())
