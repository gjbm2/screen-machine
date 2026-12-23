"""Which Smithsonian scan becomes which colony, and what living tissue it wears (assets_scans.py does the work).

A pick's number is the scan's key under "smithsonian" in scene/SOURCES.json. Colours are linear albedo.
"""
from __future__ import annotations

from dataclasses import dataclass

BROWN, TAN, ROSE, OLIVE, CLAY, MUSTARD = (.150, .095, .032), (.210, .150, .065), (.170, .085, .085), (.075, .120, .045), (.130, .075, .035), (.260, .170, .035)
PALE, WHITE_TIP = (.45, .40, .28), (.62, .58, .50)
RUBBLE = (.28, .22, .14)


@dataclass
class Kind:
    tissue: tuple
    tip: tuple = PALE
    grow: float = 1.0           # how strongly tips and rims show
    reach: float = 0.05         # what counts as a tip: the smoothing radius, as a share of the colony's radius
    radius: float = 0.2         # a usual radius, metres
    faces: int = 40000


KINDS = {
    "table": Kind(BROWN, radius=.55, faces=70000, reach=.03), "staghorn": Kind(BROWN, radius=.24, reach=.06, faces=30000),
    "bushy": Kind(BROWN, radius=.17, reach=.06, faces=45000), "pocillopora": Kind(ROSE, tip=(.34, .24, .21), grow=.8, radius=.14, reach=.06, faces=45000),
    "massive": Kind(TAN, grow=0.0, radius=.30, faces=24000), "finger": Kind(TAN, tip=(.38, .31, .19), grow=.7, radius=.26, reach=.08),
    "brain": Kind((.150, .105, .040), tip=(.24, .19, .09), grow=.6, radius=.17, reach=.02, faces=40000), "plate": Kind(CLAY, radius=.24, reach=.035),
    "encrusting": Kind(CLAY, tip=(.24, .16, .09), grow=.5, radius=.18, reach=.05, faces=24000), "fire": Kind(MUSTARD, tip=WHITE_TIP, radius=.24, reach=.035),
    "mushroom": Kind(BROWN, tip=(.27, .20, .10), grow=.5, radius=.075, reach=.04, faces=20000), "rubble": Kind(RUBBLE, grow=0.0, radius=.05, faces=1800),
    "star": Kind((.05, .11, .30), grow=0.0, radius=.12, faces=14000),
}


@dataclass
class Pick:
    scan: int                                   # its key in scene/SOURCES.json
    cut: float = 0.0                            # share of the height to take off the bottom (the plinth)
    turn: tuple = (0, 0, 0)                     # degrees about x, y (up), z, to stand it as it grew
    tissue: tuple | None = None                 # colonies of one kind differ, within browns, olives and tans
    tip: tuple | None = None
    radius: float | None = None


LILAC, SKY = (.36, .30, .46), (.27, .35, .47)
PICKS = {
    "table_1": Pick(100, .20), "table_2": Pick(113, .23, tissue=(.120, .108, .036)), "table_3": Pick(114, .27, tissue=(.165, .088, .040)),
    "table_4": Pick(6, tissue=(.130, .100, .045)), "table_5": Pick(7, radius=.34, tip=SKY),
    "staghorn_1": Pick(104), "staghorn_2": Pick(20, tissue=(.195, .125, .036)), "staghorn_3": Pick(103, .17, tissue=(.120, .098, .062), tip=SKY),
    "staghorn_4": Pick(2, tissue=(.092, .115, .042)),
    "bushy_1": Pick(106, .28, tip=LILAC), "bushy_2": Pick(15, .25, tissue=(.100, .115, .040)), "bushy_3": Pick(110, .21, tissue=(.180, .130, .055)),
    "bushy_4": Pick(117, .24, tissue=(.170, .088, .058)), "bushy_5": Pick(118, .27, tissue=(.130, .092, .066), tip=LILAC), "bushy_6": Pick(102, .22),
    "pocillopora_1": Pick(167), "pocillopora_2": Pick(158, tissue=(.150, .105, .052)), "pocillopora_3": Pick(162), "pocillopora_4": Pick(163, tissue=(.155, .092, .070)),
    "pocillopora_5": Pick(161, tissue=(.140, .100, .055)),
    "massive_1": Pick(209), "massive_2": Pick(203, tissue=(.165, .118, .090)), "massive_3": Pick(175, tissue=(.170, .155, .055)), "massive_4": Pick(207, tissue=(.150, .115, .055)),
    "finger_1": Pick(171), "finger_2": Pick(180, tissue=(.170, .145, .058)), "finger_3": Pick(210, .30, tissue=(.175, .118, .080)), "finger_4": Pick(190),
    "brain_1": Pick(71), "brain_2": Pick(53, tissue=(.170, .125, .050)), "brain_3": Pick(28, tissue=OLIVE), "brain_4": Pick(41), "brain_5": Pick(216, tissue=(.110, .110, .045)),
    "brain_6": Pick(32, .42, tissue=(.140, .080, .050)),
    "plate_1": Pick(142), "plate_2": Pick(145, tissue=(.125, .100, .038)), "plate_3": Pick(149), "plate_4": Pick(148, tissue=(.110, .088, .050)), "plate_5": Pick(69, .20, tissue=(.165, .140, .042)),
    "encrusting_1": Pick(125, .42), "encrusting_2": Pick(135, tissue=(.150, .068, .070)), "encrusting_3": Pick(133, .30), "encrusting_4": Pick(119, .36, tissue=(.090, .108, .042)),
    "fire_1": Pick(130, .24), "fire_2": Pick(86), "fire_3": Pick(212),
    "mushroom_1": Pick(67), "mushroom_2": Pick(68, turn=(-90, 0, 0), tissue=(.150, .080, .075)), "mushroom_3": Pick(79, .40), "mushroom_4": Pick(64, tissue=(.105, .115, .045)),
    "rubble_1": Pick(165), "rubble_2": Pick(21), "rubble_3": Pick(16), "rubble_4": Pick(37), "rubble_5": Pick(172), "rubble_6": Pick(116, .25),
    "star_1": Pick(245, radius=.11),
}
