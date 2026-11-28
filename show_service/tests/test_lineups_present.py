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
