s=open('/tmp/claude-1000/s/509632751876/scratchpad/manta/round_edit.py').read()
exec(s[:s.index("put('aquarium/tools/bigtank_manta.py'")])
put('aquarium/tools/bigtank_open.py',[
 ('def _answer(r, to, dt, lag):','def _answer(r, to, dt, lag, undo=UNDO):'),
 ('min(UNDO * dt, abs(r))','min(undo * dt, abs(r))'),
 ('back, first=0.0, hold=0.0):','back, first=0.0, hold=0.0, undo=UNDO):'),
 ('        w = _answer(w, first, .35, lag)','        w = _answer(w, first, .35, lag, undo)'),
 ('            r = _answer(r, side * hard, .35, lag)','            r = _answer(r, side * hard, .35, lag, undo)'),
 ("its wing's end.\"\"\"\n    a = b = near","its wing's end. `undo`: how fast it undoes a turn, if not as UNDO says.\"\"\"\n    a = b = near"),
])
put('aquarium/tools/bigtank_manta_swim.py',[
 ('''        late = LATE if self.pushed else 0.0
        fast, soon_yaw = max(self.speed, .5 * (self.speed + self.base) if self.pushed else 0.0, .4), self.yaw + .5 * self.w * late
        me = x + np.sin(soon_yaw) * self.speed * late, z - np.cos(soon_yaw) * self.speed * late, self.yaw + self.w * late, fast, self.w, HARD if self.pushed else HARD_CALM, self._late(), .62 * bl, fin, *map(float, self.room)
        clear = O.last(*me)
''','''        fast = max(self.speed, .5 * (self.speed + self.base) if self.pushed else 0.0, .4)
        me = x, z, self.yaw, fast, self.w, HARD, self._late() - ANSWER_LAG + HARD_LAG, .62 * bl, fin, *map(float, self.room)
        clear = O.last(*me, 0.0, 0.0, UNDO)
'''),
 ('O.last(*me, _makes(turn), HOLD)','O.last(*me, _makes(turn), HOLD, UNDO)'),
 ('''        # (From where it will be when its wings have begun to answer, and at the speed it is getting back to: come slow out of a turn it had .1 m to
        # spare, and a second later, swimming again, two metres too little)
''','''        # (At the speed it is getting back to: come slow out of a turn it had .1 m to spare, and a second later, swimming again, two metres too little)
'''),
 ('LATE = .35                                      # seconds before its wings begin to answer what it asks (they are pushed there, not set)\n',''),
 ('HARD_CALM = .30                                # rad/s: the hardest turn it counts on, going its own way ...\nHARD = .26 ','HARD_LAG, UNDO = 1.7, .08                       # a hard turn: the seconds it takes to come, and how fast a turn the other way is undone first, rad/s each second (checks/undo3.py. The\n#                                                old .03 gave up the good side after one second\'s dodge, and took it round by the glass)\nHARD = .24 '),
])
