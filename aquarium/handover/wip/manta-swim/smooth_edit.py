p='aquarium/tools/bigtank_manta_swim.py'; s=open(p).read()
def sub(a,b,k=1):
    global s
    assert s.count(a)==k,(a[:80],s.count(a)); s=s.replace(a,b)
sub('''@njit(cache=True)
def _clip(v, lo, hi):
    return min(max(v, lo), hi)
''','''@njit(cache=True)
def _clip(v, lo, hi):
    return min(max(v, lo), hi)


@njit(cache=True)
def _follow(now, pace, to, most, soon, dt):
    """(now, pace) a step later: it goes to `to` as a muscle moves a limb, by a push. Its pace is never set, only pushed: towards one that takes it there in
    about `soon` seconds, that nears `most` a second for a long way and never meets it, and that dies away as it arrives, so that it does not go past.
    (At a fixed rate it started and stopped dead: "abrupt", owner, 24 Dec, of the sharks.)"""
    pace += (most * np.tanh((to - now) / (soon * most)) - pace) * (1 - np.exp(-dt / (.25 * soon)))
    return now + pace * dt, pace
''')
sub('"ease", "run", "push", "started",','"ease", "run", "push", "started", "v_amp", "v_bend", "v_banked", "v_pull", "v_roll", "v_lean",')
sub("s.amp = _slew(s.amp, amp, .5 * dt)","s.amp, s.v_amp = _follow(s.amp, s.v_amp, amp, .6, .35, dt)")
sub("s.bend = _slew(s.bend, s.turn * (1 - s.ease_off * min(fall, .85)), s.turn_rate * dt)","s.bend, s.v_bend = _follow(s.bend, s.v_bend, s.turn * (1 - s.ease_off * min(fall, .85)), 1.5 * s.turn_rate, .25, dt)")
sub("s.banked = _slew(s.banked, lay, s.roll_rate * dt)","s.banked, s.v_banked = _follow(s.banked, s.v_banked, lay, s.roll_rate, .25, dt)")
i=s.index("        pull_[f] = _slew(pull_[f], "); j=s.index("\n",i); line=s[i:j]
assert line.endswith(", 1.5 * dt)"); s=s[:i]+line.replace("pull_[f] = _slew(pull_[f], ","pull_[f], s.v_pull = _follow(pull_[f], s.v_pull, ")[:-len(", 1.5 * dt)")]+", 2.0, .12, dt)"+s[j:]
i=s.index("        roll_[f] = _slew(roll_[f], "); j=s.index("      # (turning on the spot",i); line=s[i:j]
assert line.endswith(", 1.5 * dt)"); s=s[:i]+line.replace("roll_[f] = _slew(roll_[f], ","roll_[f], s.v_roll = _follow(roll_[f], s.v_roll, ")[:-len(", 1.5 * dt)")]+", 2.0, .12, dt)"+s[j:]
sub("s.lean = _slew(s.lean, _clip(lean, -wide, wide), s.lean_rate * dt)","s.lean, s.v_lean = _follow(s.lean, s.v_lean, _clip(lean, -wide, wide), 1.5 * s.lean_rate, .2, dt)")
# what it asks: the turn, the climb and the roll come and go by a push as well; quicker only with a wall or another animal close
sub('''        self.want = (turn, float(self.base), float(np.clip(climb, -.5, 1.1)), float(roll), bool(glide)''','''        close = max(self.walled, near, min(self.pushed, 1.0) * float(np.clip((2.0 - (self.ahead.near(self) if hasattr(self.ahead, "near") else 0.0)) / 1.5, 0, 1)))
        self.close += (close - self.close) * min(dt / .15, 1.0)
        soon = .5 - .32 * self.close
        for q, (to, most) in enumerate(((turn, .5), (float(np.clip(climb, -.5, 1.1)), .6), (float(roll), 1.2))):
            self.asks[q], self.asks_pace[q] = _follow(self.asks[q], self.asks_pace[q], to, most * (1 + 1.5 * self.close), soon, dt)
        turn, climb, roll = self.asks
        self.want = (float(turn), float(self.base), float(climb), float(roll), bool(glide)''')
sub("        self.pushed = 0.0                                            #","        self.asks, self.asks_pace, self.close = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], 0.0      # turn, climb and roll as it asks them, and how fast each is changing\n        self.pushed = 0.0                                            #")
compile(s,p,'exec'); open('/tmp/claude-1000/s/509632751876/scratchpad/manta/swim_smooth.py','w').write(s); print('side file written', s.count('_slew('))
