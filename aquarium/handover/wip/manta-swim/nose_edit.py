s=open('/tmp/claude-1000/s/509632751876/scratchpad/manta/round_edit.py').read()
exec(s[:s.index("put('aquarium/tools/bigtank_manta.py'")])
put('aquarium/tools/bigtank_manta_swim.py',[
 ('''        pitching = s.loop if looping else lift * cr + (s.bend + s.due_pull * (s.due - s.bend)) * sr      # (a banked turn's pull comes on with the turn, and stays while the turn is eased: gone as well, the nose went on falling)
''','''        # (a banked turn's pull comes on with the turn. While the turn is eased for a falling nose it stays: gone as well, the nose went on falling. With the
        # nose up it goes with the turn: left on, it stood the body up at the wall)
        eased = _clip(s.bend, min(s.due, 0.0), max(s.due, 0.0))
        pitching = s.loop if looping else lift * cr + (eased + (s.due - eased) * _clip((s.climb - s.pitch) / .10, 0.0, 1.0)) * sr
'''),
 ('yawing + (_clip(s.bend, min(s.due, 0.0), max(s.due, 0.0)) - s.bend) * cr','yawing + (eased - s.bend) * cr'),
 ('"due_pull": 1.0,',''),
 ('HARD = .30 ','HARD = .26 '),
])
