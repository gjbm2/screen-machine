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


def test_a_card_that_cannot_do_4k_goes_back_to_its_own_size_and_knows_it_the_next_time(tmp_path):
    f = Fit(tmp_path / "fit.json", 1)
    f.start(0.5, ("reef", (3840, 2160)), "reef in 4K")
    assert not f.too_big("reef in 4K") and any(f.look(34.0, 28.0, 60.0, t) for t in range(0, 20, 2)) and f.too_big("reef in 4K")
    f.start(0.5, ("reef", (2560, 1440)))
    assert not any(f.look(22.0, 45.0, 60.0, t) for t in range(20, 60, 2)), "there is nothing smaller"
    assert Fit(tmp_path / "fit.json", 1).too_big("reef in 4K") and not Fit(tmp_path / "fit.json", 0).too_big("reef in 4K")


def test_a_painting_that_closes_over_the_scene_does_not_push_it_down():
    f, seen = run(lambda s: 10.0 + s, n=30)
    was = f.share
    assert not any(f.look(21.0, 50.0, 60.0, t) for t in (60, 62, 64, 66)) and not f.look(11.0, 60.0, 60.0, 68) and f.share == was
    assert any(f.look(21.0, 50.0, 60.0, t) for t in range(70, 90, 2)) and f.share < was


def test_nothing_is_learned_while_a_painting_moves(tmp_path):
    f = Fit(tmp_path / "fit.json", 0)
    f.start(0.67, "reef")
    f.busy(20.0, 0.0)
    f.busy(8.0, 5.0)                                                # a shorter one does not end it
    assert not any(f.look(18.0, 50.0, 60.0, t) for t in range(0, 20, 2)) and not f.barred
    assert not any(f.look(13.0, 60.0, 60.0, t) for t in range(20, 60, 2)) and f._read()["0 / reef"][:2] == [0.67, 0.0]


def test_the_first_pictures_of_a_scene_do_not_count():
    f = Fit()
    f.start(0.667, "jellies")
    assert not any(f.look(25.7, 43.0, 60.0, t) for t in (0.0, 2.0, 4.0)) and f.share == 0.667
    _, seen = run(lambda s: 7 + 11 * s * s, least=0.667)        # 12 ms at first, 18 whole
    assert seen[-1] == 0.77 and seen == sorted(seen)


def test_the_next_opening_starts_where_the_last_one_settled(tmp_path):
    """28 Dec: each step is a hitch, and they all came in the half minute after a scene had opened."""
    cost = lambda s: 6 + 12 * s * s
    f, seen = run(cost, fit=Fit(tmp_path / "fit.json", 1), n=40)
    assert seen[0] == 0.5 and seen[-1] == f.share > 0.7
    again, seen = run(cost, fit=Fit(tmp_path / "fit.json", 1), n=40)
    assert set(seen) == {f.share}
    assert run(cost, fit=Fit(tmp_path / "fit.json", 0), n=1)[1] == [0.5], "another card has its own"
    slow, seen = run(lambda s: 20 * s * s + 5, fit=Fit(tmp_path / "fit.json", 1), n=40)       # it has become heavier: down once, and kept so
    assert seen[-1] < f.share and run(lambda s: 20 * s * s + 5, fit=Fit(tmp_path / "fit.json", 1), n=40)[1][0] == seen[-1]
    (tmp_path / "fit.json").write_text("{")
    assert run(cost, fit=Fit(tmp_path / "fit.json", 1), n=1)[1] == [0.5]
