"""Half (settled.py): those that step 30 times a second go out as smoothly as those that step 60."""
import numpy as np

from aquarium.service import protocol as P
from aquarium.service.world.settled import halfway


def one(**kw):
    r = np.zeros(1, P.REC)
    r["q"][:, 3] = 32767
    for k, v in kw.items():
        r[k] = v
    return r


def test_the_middle():
    a = one(p=(0, 10, -4), phase=65000, pect=100, amp=10, pamp=250, bend=-100, k=(-128, 5, 127), q=(0, 0, 0, 32767))
    b = one(p=(2, 20, -8), phase=464, pect=65236, amp=20, pamp=252, bend=50, k=(-126, 7, 127), q=(0, 0, -23170, -23170))
    m = halfway(a, b)[0]
    assert m["p"].tolist() == [1, 15, -6]
    assert int(m["phase"]) == 65500 and int(m["pect"]) == 65436         # the short way round
    assert (int(m["amp"]), int(m["pamp"]), int(m["bend"]), m["k"].tolist()) == (15, 251, -25, [-127, 6, 127])
    q = m["q"] / 32767                                                  # an eighth of a turn: half of the quarter between them
    assert abs(np.linalg.norm(q) - 1) < 1e-3 and abs(2 * np.arccos(q[3]) - np.pi / 4) < 1e-2 and q[2] > 0


def test_who_jumps_or_hides_waits_for_the_step():
    a = one(p=(1, 1, 1), flags=P.TELEPORT)
    for flags in (P.TELEPORT, P.HIDDEN):
        m = halfway(a, one(p=(9, 9, 9), flags=flags))[0]
        assert m["p"].tolist() == [1, 1, 1] and m["flags"] == 0
    m = halfway(one(p=(1, 1, 1), flags=P.HIDDEN), one(p=(9, 9, 9)))[0]
    assert m["p"].tolist() == [1, 1, 1] and m["flags"] == P.HIDDEN
