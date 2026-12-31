"""Bodies that only follow what they are asked, late and with limits: for proving life.py in seconds, not for looking at. (No water, no touch: where
they overlap something, that is counted, not mended.)"""
import math
import numpy as np


class Plain:
    def __init__(self, X, yaw, L, lag=.25, turn=4.0):
        n = len(X)
        self.X, self.vel, self.yaw, self.tip = X.copy(), np.zeros((n, 3)), yaw.copy(), np.zeros(n)
        self.L, self.lag, self.most = L, lag, turn

    @property
    def fwd(self):
        c = np.cos(self.tip)
        return np.stack([np.sin(self.yaw) * c, np.sin(self.tip), -np.cos(self.yaw) * c], 1)

    def step(self, dt, life):
        self.vel += (life.want - self.vel) * min(dt / self.lag, 1)
        self.X += self.vel * dt
        hard = self.most * (1 + 2 * life.alarm) * dt
        self.yaw += np.clip((life.head - self.yaw + math.pi) % (2 * math.pi) - math.pi, -hard, hard)
        self.tip += np.clip(life.tip - self.tip, -3 * dt, 3 * dt)
