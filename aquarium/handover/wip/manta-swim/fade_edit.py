s=open('/tmp/claude-1000/s/509632751876/scratchpad/manta/round_edit.py').read()
exec(s[:s.index("put('aquarium/tools/bigtank_manta.py'")])
put('aquarium/tools/bigtank_manta_swim.py',[
 ('"due_lag": 1.0','"due_lag": 3.5'),
 ('1.5 * s.turn_rate, .25, dt)','1.5 * s.turn_rate, .12, dt)'),
 ('lay, s.roll_rate, .25, dt)','lay, s.roll_rate, .12, dt)'),
 ('''            wall = 1.0
        self.way_out = side if wall > 0 else 0.0
''','''            wall = 1.0
        if self.way_out:
            wall = max(wall, self.walled - dt / 1.5)                  # (it lets go by and by: let go at once it lost its bank within half a second, sped up, and was too late to begin again)
        self.way_out = side if wall > 0 else 0.0
'''),
])
