import sys; sys.path.insert(0,'/tmp/claude-1000/s/509632751876/scratchpad/manta')
from put import put
put('bigtank_manta_swim.py',[
("            self.mind.lag = self._late()\n            self._way = self.mind.turn(self.pos, self.yaw, self.speed, .1, self.room, eager, self.w, self.shun)\n",
"""            self.mind.lag = self._late()
            # (with a wish for the glass, and far from it, it goes that way: to anywhere along it, as it goes across the tank at other times. Its liking for
            # the front reaches some eight metres, and from the back of a tank 22 m deep it never came: checks/sweeps.py)
            if eager > 1 and self.pos[2] < self.glass - FAR_FROM_GLASS:
                eager = 1.0
                if not self.nearing or self.mind.over <= 0:
                    self.nearing, self.mind.aim = True, np.array([self.mind.rng.uniform(.6 * self.room[0], .6 * self.room[1]), self.glass - 3.0])
                self.mind.over = 14.0
            elif self.nearing:
                self.nearing = False
                self.mind.over = min(self.mind.over, 0.0) if eager > 1 else self.mind.over
            self._way = self.mind.turn(self.pos, self.yaw, self.speed, .1, self.room, eager, self.w, self.shun)
"""),
("        self.rest, self.resting = 5.0, False\n","        self.rest, self.resting, self.nearing = 5.0, False, False\n"),
("EAGER, PATIENCE = 6.0, 60.0 ","FAR_FROM_GLASS = 6.0                            # metres: further off than this an urge for the glass first brings it nearer\nEAGER, PATIENCE = 6.0, 60.0 "),
])
