"""The false painting's motor (smsound/panel.py, room_service/adapters/ambience.py; docs/SOUND.md)."""
import asyncio

import numpy as np
import pytest

from room_service.adapters import ambience as A
from smsound import panel as P

EVT = {"type": "session.panel", "session": "s-1", "screen": "north-screen", "way": "up", "pts": 12.5, "seconds": 2.1,
       "sound": "motor"}


@pytest.mark.parametrize("way", ["up", "down"])
@pytest.mark.parametrize("seconds", [0.6, 1.2, 2.1, 3.0, 9.0])
def test_a_sound_is_as_long_as_the_move_and_never_silent_or_clipped(way, seconds):
    rng = np.random.default_rng(1)
    x = (0.05 * rng.standard_normal(6 * P.RATE)).astype(np.float32)
    y = P.lay(x, P.SOUNDS["motor"][way], seconds, way)
    assert len(y) == round(seconds * P.RATE) and np.abs(y).max() < P.PEAK
    r = [float(np.sqrt(np.mean(c ** 2))) for c in np.array_split(y, max(3, int(seconds * 10)))]
    assert min(r) > 0.5 * float(np.median(r))
    assert abs(y[0]) < 1e-6 and abs(y[-1]) < 1e-6


def make(tmp_path, playing=None):
    sent = []
    ad = A.AmbienceAdapter(tmp_path, lambda *a: pytest.fail("sent to every page of the screen"),
                           to_glass=lambda s, t, d: sent.append((s, t, d)) or True)

    async def says():
        return playing

    async def broken():
        raise OSError("nobody there")
    ad.music_checks = lambda screen: [broken(), says()]
    return ad, sent


def tell(ad, evt):
    async def go():
        ad.on_stream_event(evt)
        await asyncio.gather(*ad._cues)
    asyncio.run(go())


def test_the_screens_page_is_told_when_the_painting_moves(tmp_path):
    ad, sent = make(tmp_path)
    tell(ad, {**EVT, "type": "session.transition"})
    tell(ad, {**EVT, "sound": None})                             # a painting that makes no sound
    assert sent == []
    tell(ad, EVT)
    assert sent == [("north-screen", A.PANEL_MSG, {"session": "s-1", "way": "up", "pts": 12.5, "seconds": 2.1, "volume": 100,
                                                   "path": f"/audio/panel/motor-up-2100.wav?v={P.MADE}"})]


def test_its_row_turns_it_down_or_off_and_is_kept(tmp_path):
    ad, sent = make(tmp_path)
    assert asyncio.run(ad.apply({"motor": {"volume": 40}})).status == "ok"
    tell(ad, EVT)
    assert sent[-1][2]["volume"] == 40
    assert asyncio.run(ad.apply({"motor": "off"})).status == "ok"
    tell(ad, EVT)
    assert len(sent) == 1
    again, _ = make(tmp_path)
    again.restore()
    assert again.value == {"fire": "screen", "motor": "off"}
    for bad in ({"output": "sonos:drawing-room"}, {"volume": 101}, "on"):
        with pytest.raises(ValueError):
            ad.normalize("motor", bad)


def test_music_silences_it(tmp_path):
    ad, sent = make(tmp_path, "karaoke")
    tell(ad, EVT)
    assert sent == []
