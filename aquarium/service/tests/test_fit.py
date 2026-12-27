from aquarium.service.fit import STEPS, Fit


def run(cost, least=0.5, n=60, want=60.0, fit=None, t0=0.0):
    """cost(share) -> ms of the card's time; the picture's rate follows from it."""
    f = fit or Fit()
    f.start(least, "reef")
    seen = []
    for i in range(n):
        ms = cost(f.share)
        f.look(ms, min(want, 1000 / ms), want, t0 + 2.0 * i)
        seen.append(f.share)
    return f, seen


def test_a_card_with_time_to_spare_draws_the_whole_picture():
    f, seen = run(lambda s: 2 + 6 * s * s)
    assert f.share == 1.0 and seen == sorted(seen)


def test_a_slow_card_stays_at_the_least():
    _, seen = run(lambda s: 28 + 20 * s * s)
    assert set(seen) == {0.5}


def test_in_between_it_settles_and_stays():
    f, seen = run(lambda s: 5 + 15 * s * s, n=200)
    assert 0.5 < f.share < 1.0 and len(set(seen[30:])) == 1


def test_a_step_that_is_too_much_is_given_back_and_left_alone():
    f, _ = run(lambda s: 2 + 6 * s * s)
    f, seen = run(lambda s: 2 + 18 * s * s, fit=f, t0=200, n=100)      # more has come into the picture
    assert seen[0] == 1.0 and seen[-1] < 0.95 and len(set(seen[20:])) == 1


def test_a_card_that_just_misses_draws_a_little_less_than_the_scene_asks():
    f, seen = run(lambda s: 3 + 14 * s * s, least=1.0, n=600)       # 17 ms whole
    assert seen[0] == 1.0 and f.share == 0.88 and len(set(seen[10:])) == 1


def test_never_much_less_than_the_scene_asks_for():
    _, seen = run(lambda s: 40.0, least=1.0)
    assert min(seen) == 0.77


def test_another_scene_or_another_view_begins_again():
    f, _ = run(lambda s: 1.0)
    assert f.start(0.5, "reef") == 1.0 and f.start(0.5, "kelp") == 0.5
    assert STEPS[0] == 0.5


def test_no_reading_changes_nothing():
    f = Fit()
    f.start(0.5, "reef")
    assert not any(f.look(0.0, 60.0, 60.0, i) for i in range(20)) and f.share == 0.5


def test_the_first_pictures_of_a_scene_do_not_count():
    f = Fit()
    f.start(0.667, "jellies")
    assert not any(f.look(25.7, 43.0, 60.0, t) for t in (0.0, 2.0, 4.0)) and f.share == 0.667
    _, seen = run(lambda s: 7 + 11 * s * s, least=0.667)        # 12 ms at first, 18 whole
    assert seen[-1] == 0.77 and seen == sorted(seen)
