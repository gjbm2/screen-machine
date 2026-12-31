s=open('/tmp/claude-1000/s/509632751876/scratchpad/manta/round_edit.py').read()
exec(s[:s.index("put('aquarium/tools/bigtank_manta.py'")])
put('aquarium/tools/bigtank_manta_swim.py',[
 # the ledges: only the height it wants, not the rule for the sand
 ('''        lies = max(abs(self.bank), .85 * float(np.clip((abs(self.want[0]) - .18) / .08, 0, 1)))      # (or will in a second: a hard turn lays it over 49 degrees)
        self.tilt += (lies - self.tilt) * min(dt / (.4 if lies > self.tilt else 1.5), 1.0)
''','        self.tilt += (abs(self.bank) - self.tilt) * min(dt / 1.5, 1.0)\n'),
 ('(r[:, 3] + OVER_ROCK - .35 *','(r[:, 3] - .35 *'),
 ('high = float(np.clip(high, self.ground + reach + .25, self.top - reach - .25))','high = float(np.clip(high, self.ground + reach + .25 + OVER_ROCK * float(np.clip((self.ground - self.low) / .3, 0, 1)), self.top - reach - .25))'),
 # the roll into a hard turn before the nose
 ('_GAINS = {"due_lag"','_GAINS = {"roll_first": 0.0, "due_lag"'),
 ('        down = max(down, s.pull_high * high)\n','''        # (But the roll into a hard turn comes before the nose: come slow and nose up over a ledge, all its twist went on bringing the nose down, and
        # asked to turn from a wall it lay level for four seconds)
        first = s.roll_first * hard * _clip((abs(off) - .2) / .3, 0.0, 1.0)
        down = max(down, s.pull_high * high) * (1 - first)
'''),
 ('-min(down, max(.6 * both, s.pull_high * high))','-min(down, max(.6 * both, s.pull_high * high) * (1 - first))'),
 ('max(min(s.pull_most * grip, .6 * both), (.55 + .25 * s.back) * sunk))','max(min(s.pull_most * grip, .6 * both) * (1 - first), (.55 + .25 * s.back) * sunk))'),
])
