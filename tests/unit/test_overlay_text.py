"""The overlay action's text is rendered as every instruction's is (now(), _event, the context's vars, the screen's
name), and template code never reaches a screen (27 Nov: the replay's overlay showed its raw {{ }} on both TVs: the
handler rendered with dict_substitute, which has no now())."""
from datetime import datetime

import routes.display as display
import routes.scheduler_handlers as sh


def sent_overlays(monkeypatch):
    sent = []
    monkeypatch.setattr(display, "send_overlay", lambda **kw: sent.append(kw))
    monkeypatch.setattr(sh, "get_qr", lambda **k: "")
    return sent


def overlay(text, ctx=None, dest="north-screen"):
    return sh.handle_overlay({"action": "overlay", "duration": "8s", "text": text}, ctx or {"vars": {}},
                             datetime.now(), [], dest)


def test_now_the_event_the_vars_and_the_screen_name_render(monkeypatch):
    sent = sent_overlays(monkeypatch)
    today = datetime.now().strftime("%Y-%m-%d")
    overlay("{% set d = _event.payload.day %}{{ n }} pictures, {{ 'today' if d == now().strftime('%Y-%m-%d') else d }}"
            " on {{ SCREEN_NAME }}", {"vars": {"n": 8}, "_event": {"payload": {"day": today}}})
    assert len(sent) == 1
    assert sent[0]["substitutions"]["TEXT"] == "8 pictures, today on north-screen"
    assert sent[0]["screens"] == ["north-screen"] and sent[0]["duration"] == 8000


def test_plain_text_goes_up_as_it_is(monkeypatch):
    sent = sent_overlays(monkeypatch)
    overlay("Scheduling will be suspended for 2 hours.")
    assert sent[0]["substitutions"]["TEXT"] == "Scheduling will be suspended for 2 hours."


def test_a_text_that_does_not_render_shows_nothing(monkeypatch):
    sent = sent_overlays(monkeypatch)
    overlay("{{ 1 // 0 }} pictures")
    overlay("{% if %}broken")
    assert sent == []


def test_a_card_of_its_own_gets_its_fields_rendered_and_upper_cased(monkeypatch):
    """template names the overlay file, fields its values (15 Dec, the replay's card): each rendered as text is."""
    sent = sent_overlays(monkeypatch)
    sh.handle_overlay({"action": "overlay", "duration": "8s", "text": "Replaying", "template": "overlay_replay.html.j2",
                       "fields": {"day": "{{ day }}", "pictures": "{{ n }}", "where": "both screens"}},
                      {"vars": {"n": 8, "day": "2026-12-15"}}, datetime.now(), [], "north-screen")
    assert sent[0]["html"] == "overlay_replay.html.j2"
    assert sent[0]["substitutions"] == {"TEXT": "Replaying", "DAY": "2026-12-15", "PICTURES": "8", "WHERE": "both screens"}


def test_no_template_means_the_guidance_box(monkeypatch):
    sent = sent_overlays(monkeypatch)
    overlay("Hello")
    assert sent[0]["html"] == "overlay_guidance.html.j2"


def test_a_field_that_does_not_render_shows_nothing(monkeypatch):
    sent = sent_overlays(monkeypatch)
    sh.handle_overlay({"action": "overlay", "text": "ok", "template": "overlay_replay.html.j2",
                       "fields": {"pictures": "{{ 1 // 0 }}"}}, {"vars": {}}, datetime.now(), [], "north-screen")
    assert sent == []


def card(**subs):
    """The replay's card as the screens get it: its words, line by line (tags, styles and scripts taken out)."""
    import re
    from routes.utils import dict_substitute
    html = dict_substitute(open("routes/overlays/overlay_replay.html.j2", encoding="utf-8").read(),
                           {"PICTURES": "8", "WHERE": "both screens", "MINUTES": "about 2 minutes", **subs})
    html = re.sub(r"<(style|script)>.*?</\1>", "", html, flags=re.S)
    return [t.strip() for t in re.sub(r"<[^>]+>", "\n", html).split("\n") if t.strip()]


def test_the_replay_card_reads_a_studio_theme():
    lines = card(DAY="2026-12-14", TODAY="", THEME="'Heavy Maintenance' (Maker of wrong objects). Eight photographs show "
                 "domestic cleaning tools remade in impossible, dense industrial metals. A chamois cloth cast in lead.")
    assert lines[:4] == ["Replaying 14 December", "Heavy Maintenance", "Maker of wrong objects",
                         "Eight photographs show domestic cleaning tools remade in impossible, dense industrial metals."]
    assert lines[4] == "8 pictures" and lines[-1] == "about 2 minutes"


def test_the_replay_card_reads_an_older_theme_and_an_apostrophe():
    lines = card(DAY="2026-11-30", TODAY="", THEME="The theme for today is 'The Saltire and the Thistle,' inspired by "
                 "St. Andrew's Day, Scotland's national day. Focus on the interplay between the cross and the thistle.")
    assert lines[1] == "The Saltire and the Thistle"
    assert lines[2].startswith("Inspired by St. Andrew\u2019s Day, Scotland\u2019s national day. Focus on")


def test_the_replay_card_uses_the_days_own_title_and_card_when_it_is_that_day():
    lines = card(DAY="2026-12-15", TODAY="1", THEME="'Settlement' (Painter of rooms). Eight oil paintings of low parlours.",
                 ART_TITLE="Settlement", ART_LABEL="Basement parlours shudder and crack.")
    assert lines[:4] == ["Replaying today", "Settlement", "Painter of rooms", "Basement parlours shudder and crack."]
    other = card(DAY="2026-12-14", TODAY="", THEME="'Heavy Maintenance' (Maker of wrong objects). Eight photographs.",
                 ART_TITLE="Settlement", ART_LABEL="Basement parlours shudder and crack.")
    assert other[1] == "Heavy Maintenance" and "Basement parlours shudder and crack." not in other


def test_the_replay_card_with_no_theme_still_says_what_plays():
    lines = card(DAY="2026-12-15", TODAY="1", THEME="")
    assert lines[:2] == ["Replaying today", "Today\u2019s pictures"] and "8 pictures" in lines
