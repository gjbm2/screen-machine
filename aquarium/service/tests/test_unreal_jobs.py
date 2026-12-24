"""The queue of the one Unreal build session, beside a live picture."""
from aquarium.tools.unreal_jobs import rest_s


def test_beside_a_live_picture_it_rests_as_long_as_it_worked_and_then_goes_on():
    last = {"began": 1000.0, "ended": 1300.0}
    assert rest_s(last, 1300.0) == 300 and rest_s(last, 1500.0) == 100
    assert rest_s(last, 1600.0) == 0 and rest_s(last, 9999.0) == 0, "never held up for good"
    assert rest_s(None, 5.0) == 0, "the first job starts at once"
