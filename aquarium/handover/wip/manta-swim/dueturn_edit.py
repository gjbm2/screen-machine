s=open('/tmp/claude-1000/s/509632751876/scratchpad/manta/round_edit.py').read()
exec(s[:s.index("put('aquarium/tools/bigtank_manta.py'")])
put('aquarium/tools/bigtank_manta_swim.py',[
 ('s.due += (s.bend - s.due) * min(dt / s.due_lag, 1.0) ','s.due += (s.turn - s.due) * min(dt / s.due_lag, 1.0) '),
 ('"due_trim": 1.0,','"due_pull": 1.0,'),
 ('''lift * cr + s.bend * sr                                  # (a banked turn's pull at once: held back, its nose dropped)
        learnt = pitching + (0.0 if looping else s.due_trim * (s.due - s.bend) * sr)
''','''lift * cr + (s.bend + s.due_pull * (s.due - s.bend)) * sr      # (a banked turn's pull comes on with the turn, and stays while the turn is eased: gone as well, the nose went on falling)
'''),
 ('s.k_trim * (learnt - pitch_rate) * dt','s.k_trim * (pitching - pitch_rate) * dt'),
 ('yawing + (s.due - s.bend) * cr','yawing + (_clip(s.bend, min(s.due, 0.0), max(s.due, 0.0)) - s.bend) * cr'),
])
