s=open('/tmp/claude-1000/s/509632751876/scratchpad/manta/round_edit.py').read()
exec(s[:s.index("put('aquarium/tools/bigtank_manta.py'")])
put('aquarium/tools/bigtank_manta_swim.py',[
 ('"due_lag": 3.5,','"due_lag": 3.5, "due_trim": 1.0,'),
 ('lift * cr + s.due * sr\n','lift * cr + s.bend * sr                                  # (a banked turn\'s pull at once: held back, its nose dropped)\n        learnt = pitching + (0.0 if looping else s.due_trim * (s.due - s.bend) * sr)\n'),
 ('s.k_trim * (pitching - pitch_rate) * dt','s.k_trim * (learnt - pitch_rate) * dt'),
])
