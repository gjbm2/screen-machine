import os, py_compile
def put(P, prs, py=True):
    s=open(P).read()
    for a,b in prs:
        assert s.count(a)==1,(P,a[:70],s.count(a)); s=s.replace(a,b)
    d,n=os.path.split(P); q=os.path.join(d,'.new_'+n); open(q,'w').write(s)
    if py: py_compile.compile(q,cfile='/tmp/claude-1000/s/509632751876/scratchpad/manta/x.pyc',doraise=True)
    os.chmod(q, os.stat(P).st_mode); os.replace(q,P); print(P)
put('aquarium/tools/bigtank_manta.py',[
 ('(1 + FEATHER * max(1 - beat, 0))','(1 + FEATHER * _round(1 - beat))'),
 ('def stroke(P, phase,','''def _round(x):
    """max(x, 0) with its corner rounded: as a manta's wider wing shrank through the whole stroke into a glide, the corner changed its twist's pace in one step."""
    return .5 * (x + np.sqrt(x * x + .01))


def stroke(P, phase,'''),
])
for f in ('aquarium/unreal/Shaders/bigtank_manta_move.hlsl','aquarium/handover/wip/manta-swim/bigtank_manta_move.hlsl'):
    put(f,[('2.67 * max(1.0 - beat, 0.0)','2.67 * 0.5 * (1.0 - beat + sqrt((1.0 - beat) * (1.0 - beat) + 0.01))')],False)
put('aquarium/tools/bigtank_manta_swim.py',[
 ('FEATHER_ * max(1 - amp, 0.0))','FEATHER_ * .5 * (1 - amp + np.sqrt((1 - amp) ** 2 + .01)))'),
 ('"v_lean", "v_held",','"v_lean", "v_held", "due",'),
 ('_GAINS = {"bank_most": 1.5,','_GAINS = {"due_lag": 1.0, "bank_most": 1.5,'),
 ('        # (and with the nose above where it is wanted it lies further over','        s.due += (s.bend - s.due) * min(dt / s.due_lag, 1.0)                              # the turn it can have by now: it is this that what it feels is held against, not the turn it is still coming to\n        # (and with the nose above where it is wanted it lies further over'),
 ('        pitching = s.loop if looping else lift * cr + s.bend * sr\n','        pitching = s.loop if looping else lift * cr + s.due * sr\n'),
 ('        lean = yawing / s.yaw_gain + s.k_yaw * (yawing - yaw_rate) + s.side','        lean = yawing / s.yaw_gain + s.k_yaw * (felt - yaw_rate) + s.side'),
 ('s.side + s.k_lean * (yawing - yaw_rate) * dt','s.side + s.k_lean * (felt - yaw_rate) * dt'),
 ('        s.side = _clip(s.side','        felt = yawing if looping else yawing + (s.due - s.bend) * cr\n        s.side = _clip(s.side'),
])
