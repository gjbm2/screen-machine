"""Put the move shader with the two steering twists in, declare its inputs in manta() and teach the move check the two arguments. Run once, from
the repo's root, just before the Unreal hold that rebuilds the manta's material; it re-reads each file as it is at that moment."""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]


def sub(path, pairs):
    s = (ROOT / path).read_text()
    for a, b in pairs:
        assert s.count(a) == 1, (path, a[:70], s.count(a))
        s = s.replace(a, b)
    (ROOT / path).write_text(s)


sub("aquarium/unreal/Python/aq_bigtank.py", [
    ('''    8-9 held (the record's pamp), 12-13 and 14-15 the towed tail's curve to its right and upwards (the record's k)."""''',
     '''    8-9 held (the record's pamp), 12-13 and 14-15 the towed tail's curve to its right and upwards (the record's k). The two steering twists of
    a manta that swims by its own wings (bigtank_manta_swim.SwimManta.record): 6-7 the roll twist, radians as turns (the record's pect; 0 is
    none, so the old motion's records mean none), 16-17 the pitch twist, 1 = half a radian (the record's third k)."""'''),
    ('''"Bend": g.pair(4), "Held": g.pair(8), "TailX": g.pair(12), "TailY": g.pair(14)}, 3, [("V0", 3), ("V1", 3), ("V2", 3)])
    g.to(move, "return", "WORLD_POSITION_OFFSET")
    span = g.custom("span", "return length(E);", {"E": g.axis(0, 1, 0)}, 1)      # the instance's scale: the mesh is 1 m of span''',
     '''"Bend": g.pair(4), "Held": g.pair(8), "TailX": g.pair(12), "TailY": g.pair(14),
                     "PitchTrim": g.custom("pitch twist", "return K * 0.5;", {"K": g.pair(16)}, 1),
                     "RollTrim": g.custom("roll twist", "float p = frac(P); return p > 0.5 ? p - 1.0 : p;", {"P": g.pair(6)}, 1)},
                    3, [("V0", 3), ("V1", 3), ("V2", 3)])
    g.to(move, "return", "WORLD_POSITION_OFFSET")
    span = g.custom("span", "return length(E);", {"E": g.axis(0, 1, 0)}, 1)      # the instance's scale: the mesh is 1 m of span'''),
])
sub("aquarium/tools/bigtank_move_check.py", [
    ("                     float TailX, float TailY, float3 &V0, float3 &V1, float3 &V2) {", "                     float TailX, float TailY, float PitchTrim, float RollTrim, float3 &V0, float3 &V1, float3 &V2) {"),
    ("X, Y, Z, k[0], k[1], k[2], k[3], k[4], k[5], a, b, c);", "X, Y, Z, k[0], k[1], k[2], k[3], k[4], k[5], k[6], k[7], a, b, c);"),
    ("for amp, bend, held, tx, ty in ((1, 0, 0, 0, 0), (1.3, .87, 0, .35, 0), (1.1, -.6, .35, -.2, .3), (.8, 0, .8, 0, -.76), (1, 0, 1, .54, .54)):",
     "for amp, bend, held, tx, ty, pt, rt in ((1, 0, 0, 0, 0, 0, 0), (1.3, .87, 0, .35, 0, .3, -.2), (1.1, -.6, .35, -.2, .3, -.4, .3), (.8, 0, .8, 0, -.76, .45, 0),\n"
     "                                                   (1, 0, 1, .54, .54, -.25, .3)):"),
    ('float Phase, float Amp, float Bend, float Held, float TailX, float TailY",', 'float Phase, float Amp, float Bend, float Held, float TailX, float TailY, float PitchTrim, float RollTrim",'),
    ("ptr(f32([phase, amp, bend, held, tx, ty])), ptr(out))", "ptr(f32([phase, amp, bend, held, tx, ty, pt, rt])), ptr(out))"),
    ("now = lambda q: M.tail(M.stroke(q, phase, amp + .3 * bend, amp - .3 * bend, held), q, (tx, ty))",
     "now = lambda q: M.tail(M.stroke(q, phase, amp + .3 * bend, amp - .3 * bend, held, pitch_trim=pt, roll_trim=rt), q, (tx, ty))"),
])
shutil.copyfile(ROOT / "aquarium/handover/wip/manta-swim/bigtank_manta_move.hlsl", ROOT / "aquarium/unreal/Shaders/bigtank_manta_move.hlsl")
print("shader in, inputs declared, check updated")
