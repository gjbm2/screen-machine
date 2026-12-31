s0=open('/tmp/claude-1000/s/509632751876/scratchpad/manta/round_edit.py').read()
exec(s0[:s0.index("put('aquarium/tools/bigtank_manta.py'")])
put('aquarium/tools/bigtank_manta_swim.py',[
 ('''        me = x, z, self.yaw, fast, self.w, HARD, self._late() - ANSWER_LAG + HARD_LAG, .62 * bl, fin, *map(float, self.room)
        clear = O.last(*me, 0.0, 0.0, UNDO)
''','''        # Two forecasts. WHICH WAY by what the body does when it is going well; WHEN by what it is sure of, nose up and slow as well, from where it will
        # be when its wings begin to answer. (The careful one alone gave up the good side after a second's dodge and took it round by the glass; the
        # other alone waited too long, and six of six reached a wall)
        clear = O.last(x, z, self.yaw, fast, self.w, HARD, self._late() - ANSWER_LAG + HARD_LAG, .62 * bl, fin, *map(float, self.room), 0.0, 0.0, UNDO)
        late = LATE if self.pushed else 0.0
        to = self.yaw + .5 * self.w * late
        me = x + np.sin(to) * self.speed * late, z - np.cos(to) * self.speed * late, self.yaw + self.w * late, fast, self.w, SURE if self.pushed else SURE_CALM, self._late(), .62 * bl, fin, *map(float, self.room)
        sure = O.last(*me)
'''),
 ('        left, spared = clear[int(side > 0)], SPARED if self.pushed else .06\n','        left, spared = max(sure), SPARED if self.pushed else .06\n'),
 ('O.last(*me, float(np.clip(_makes(turn), -HARD, HARD)), HOLD, UNDO)','O.last(*me, float(np.clip(_makes(turn), -HARD, HARD)), HOLD)'),
 ('        if self.way_out and clear[int(side > 0)] < spared + (.8 if self.pushed else .3):','        if self.way_out and sure[int(side > 0)] < spared + (.8 if self.pushed else .3):'),
 ('HARD = .24 ','SURE, SURE_CALM, LATE = .26, .30, .35           # rad/s, and seconds: the turn it counts on for when it must turn away, dodging or on its own way, and how late it begins\nHARD = .24 '),
 ('HOLD, SPARED = 1.0, .25 ','HOLD, SPARED = 2.0, .25 '),
])
