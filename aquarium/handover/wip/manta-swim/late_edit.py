import os, py_compile
P='aquarium/tools/bigtank_manta_swim.py'; s=open(P).read()
def sub(a,b):
    global s
    assert s.count(a)==1,(a[:70],s.count(a)); s=s.replace(a,b)
sub('"v_roll", "v_lean",','"v_roll", "v_lean", "v_held",')
sub('''        s.ease += (s.hold - s.ease) * dt / lag
        held[f] += (s.ease - held[f]) * dt / lag
''','''        s.ease += (s.hold - s.ease) * dt / .1
        s.v_held += ((s.ease - held[f]) / lag - 2 * s.v_held) * dt / lag                  # (the two lags as one push: a rest cut short changed its pace in one step, for they differ)
        held[f] = _clip(held[f] + s.v_held * dt, 0.0, 1.0)
''')
sub('''        me = x, z, self.yaw, max(self.speed, .4), self.w, HARD, self._late(), .62 * bl, fin, *map(float, self.room)
''','''        # (From where it will be when its wings have begun to answer, and at the speed it is getting back to: come slow out of a turn it had .1 m to
        # spare, and a second later, swimming again, two metres too little)
        fast, soon_yaw = max(self.speed, .5 * (self.speed + self.base), .4), self.yaw + .5 * self.w * LATE
        me = x + np.sin(soon_yaw) * self.speed * LATE, z - np.cos(soon_yaw) * self.speed * LATE, self.yaw + self.w * LATE, fast, self.w, HARD, self._late(), .62 * bl, fin, *map(float, self.room)
''')
sub('HOLD, SPARED = 2.0, .25 ','LATE = .35                                      # seconds before its wings begin to answer what it asks (they are pushed there, not set)\nHOLD, SPARED = 2.0, .25 ')
q='aquarium/tools/.manta_new'; open(q,'w').write(s); py_compile.compile(q,cfile='/tmp/claude-1000/s/509632751876/scratchpad/manta/x.pyc',doraise=True); os.replace(q,P); print("in")
