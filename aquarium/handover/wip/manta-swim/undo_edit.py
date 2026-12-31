s=open('/tmp/claude-1000/s/509632751876/scratchpad/manta/round_edit.py').read()
exec(s[:s.index("put('aquarium/tools/bigtank_manta.py'")])
put('aquarium/tools/bigtank_manta_swim.py',[
 ('        s.due += (s.turn - s.due) * min(dt / s.due_lag, 1.0) ','        undoing = s.turn * s.due < 0 or abs(s.turn) < abs(s.due)                                  # (it lets go of a turn at once: only building one up takes its time)\n        s.due += (s.turn - s.due) * min(dt / (.25 if undoing else s.due_lag), 1.0) '),
])
put('aquarium/tools/bigtank_manta_swim.py',[
 ('''        fast, soon_yaw = max(self.speed, .5 * (self.speed + self.base), .4), self.yaw + .5 * self.w * LATE
        me = x + np.sin(soon_yaw) * self.speed * LATE, z - np.cos(soon_yaw) * self.speed * LATE, self.yaw + self.w * LATE, fast, self.w, HARD, self._late(), .62 * bl, fin, *map(float, self.room)
''','''        # (That is for one that another animal has pushed off its way. Its own way has its walls in it already, and may pass close by the glass)
        pushed = self.ahead is not None and not self.off and abs(turn - asked[0]) > .05
        self.pushed = 3.0 if pushed or self.pushed and self.way_out else max(self.pushed - dt, 0.0)
        late = LATE if self.pushed else 0.0
        fast, soon_yaw = max(self.speed, .5 * (self.speed + self.base) if self.pushed else 0.0, .4), self.yaw + .5 * self.w * late
        me = x + np.sin(soon_yaw) * self.speed * late, z - np.cos(soon_yaw) * self.speed * late, self.yaw + self.w * late, fast, self.w, HARD if self.pushed else HARD_CALM, self._late(), .62 * bl, fin, *map(float, self.room)
'''),
 ('''        pushed = self.ahead is not None and not self.off and abs(turn - asked[0]) > .05      # (its own way has its walls in it already, and may pass close by the glass)
        self.pushed = 3.0 if pushed else max(self.pushed - dt, 0.0)
''',''),
 ('HARD = .26 ','HARD_CALM = .30                                # rad/s: the hardest turn it counts on, going its own way ...\nHARD = .26 '),
 ('self.walled - dt / 1.5)','self.walled - dt / (1.5 if self.pushed else .5))'),
])
