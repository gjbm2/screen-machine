s=open('/tmp/claude-1000/s/509632751876/scratchpad/manta/round_edit.py').read()
exec(s[:s.index("put('aquarium/tools/bigtank_manta.py'")])
put('aquarium/tools/bigtank_manta_swim.py',[
 ('        self.tilt += (abs(self.bank) - self.tilt) * min(dt / 1.5, 1.0)\n','''        lies = max(abs(self.bank), .85 * float(np.clip((abs(self.want[0]) - .18) / .08, 0, 1)))      # (or will in a second: a hard turn lays it over 49 degrees)
        self.tilt += (lies - self.tilt) * min(dt / (.4 if lies > self.tilt else 1.5), 1.0)
'''),
 ('        return max(self.low, float((r[:, 3] - .35 * np.maximum(off, 0.0)).max()))','        return max(self.low, float((r[:, 3] + OVER_ROCK - .35 * np.maximum(off, 0.0)).max()))'),
 ('HOLD, SPARED = 1.0, .25 ','OVER_ROCK = .35                                 # metres more it keeps over a rock than over the sand: room for a hard turn there, its lower wing down\nHOLD, SPARED = 1.0, .25 '),
])
