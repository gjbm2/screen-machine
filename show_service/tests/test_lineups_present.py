"""light_scenes.present_lineups: line-ups cut to the groups that have lights (owner, 28 Nov: PC22's planned GigBARs
left the Hue washes resting under line-ups of bar parts alone)."""
from show_service import light_scenes as ls

LUS = {"spots-alone": {"plays": ["movers"], "into": ["verse"], "drive": [0, 1], "weight": 1.0, "features": []},
       "pars-and-derbies": {"plays": ["lamps", "derbies"], "into": ["verse"], "drive": [0, 1], "weight": 1.0,
                            "features": ["derbies"]},
       "everything": {"plays": ["lamps", "movers", "derbies"], "into": ["climax"], "drive": [0, 1], "weight": 3.0,
                      "features": []}}


def test_a_line_up_of_groups_with_no_lights_is_dropped_and_the_rest_cut_down():
    groups = {"lamps": {"members": ["hue.ne"]}, "movers": {"members": []}, "derbies": {"members": []}}
    got = ls.present_lineups(LUS, groups)
    assert set(got) == {"pars-and-derbies", "everything"}
    assert got["pars-and-derbies"]["plays"] == ["lamps"] and got["pars-and-derbies"]["features"] == []
    assert got["everything"]["plays"] == ["lamps"] and LUS["everything"]["plays"] == ["lamps", "movers", "derbies"]


def test_no_membership_yet_keeps_them_as_written():
    assert ls.present_lineups(LUS, {}) == LUS


# -- lineups_without: a needs_strobe group rests in a feel with strobe off (owner, 4 Dec) --------------------------

def test_line_ups_playing_a_resting_group_are_left_out():
    got = ls.lineups_without(LUS, ["derbies"])
    assert set(got) == {"spots-alone"}


def test_when_every_line_up_plays_it_each_is_cut_and_an_empty_one_dropped():
    lus = {"a": {"plays": ["flashes", "lamps"], "features": ["flashes"]}, "b": {"plays": ["flashes"], "features": []}}
    got = ls.lineups_without(lus, ["flashes"])
    assert got == {"a": {"plays": ["lamps"], "features": []}}
    assert lus["a"]["plays"] == ["flashes", "lamps"]


def test_nothing_resting_keeps_them_all():
    assert ls.lineups_without(LUS, []) == LUS


def test_needs_strobe_is_a_group_key():
    probs: list = []
    got = ls.parse_lights({"groups": {"flashes": {"select": "tag:strobe", "needs_strobe": True},
                                      "odd": {"select": "tag:x", "needs_strobe": "yes"}}}, probs)
    assert got["groups"]["flashes"]["needs_strobe"] is True and got["groups"]["odd"]["needs_strobe"] is False
    assert not any("flashes" in p for p in probs) and any("odd.needs_strobe" in p for p in probs)
