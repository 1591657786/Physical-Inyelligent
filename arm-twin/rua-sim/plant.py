"""Two-joint simulation, target validation, and feedback servo. No hardware interface."""
import math
import os
from collections import deque
from pathlib import Path

os.environ.setdefault("MUJOCO_GL", "disable")
import mujoco as mj
import numpy as np

from vision import camera, detect

XML = Path(__file__).resolve().parents[1] / "src" / "arm.xml"
M = mj.MjModel.from_xml_path(str(XML))
DT, DELAY, SWITCH, END = 0.01, 4, 60, 360
SUB = round(DT/M.opt.timestep)
BIAS = np.array([.025, -.012])
RATE, LIMIT, TOL = 1.5, 1.96, 5.0
assert SUB == 5 and M.nq == 2


def ik(x, y):
    """Elbow-positive branch for arm.xml. Reject outside workspace, never clamp target."""
    c = (x*x + y*y - .25**2 - .20**2)/(.10)
    if not -1 <= c <= 1:
        return None
    b = math.acos(c)
    a = math.atan2(y, x)-math.atan2(.20*math.sin(b), .25+.20*c)
    q = np.array([a, b])
    return q if np.isfinite(q).all() and np.max(np.abs(q)) <= LIMIT-.06 else None


def gate(proposal, seen, version, current):
    if version != current:
        return None, "stale"
    if not seen:
        return None, "no_unique_marker"
    if proposal not in seen:
        return None, "disagreement"
    q = ik(*seen[proposal])
    return (q, "move") if q is not None else (None, "unreachable")


class Arm:
    def __init__(self):
        self.d = mj.MjData(M)
        self.d.qpos[:] = ik(.339, 0.)
        self.d.ctrl[:] = self.d.qpos
        mj.mj_forward(M, self.d)
        self.ref = self.d.qpos.copy()
        self.cmd = self.ref.copy()
        self.queue = deque([self.ref.copy() for _ in range(DELAY)])
        self.integral = np.zeros(2)
        self.goal = None
        self.stopped = False
        self.peak_q = self.peak_rate = 0.

    def image(self, blocks):
        return camera([self.d.body("upper").xpos[:2], self.d.body("lower").xpos[:2],
                       self.d.site("tcp").xpos[:2]], blocks)

    def tcp(self):
        return self.d.site("tcp").xpos[:2].copy()

    def decide(self, action):
        if self.stopped:
            raise RuntimeError("hold latched for the remainder of this episode")
        if action is None:
            # Freeze the last setpoint. Do not discard commands in flight.
            self.stopped = True
        else:
            self.goal = action.copy()

    def tick(self):
        prev = self.cmd.copy()
        if not self.stopped:
            self.ref += np.clip(self.goal-self.ref, -RATE*DT, RATE*DT)
            if np.max(np.abs(self.goal-self.d.qpos)) < .055:
                self.integral = np.clip(self.integral+1.6*DT*(self.goal-self.d.qpos), -.06, .06)
            u = np.clip(self.ref+self.integral, -LIMIT, LIMIT)
            self.cmd = prev+np.clip(u-prev, -RATE*DT, RATE*DT)
        self.queue.append(self.cmd.copy())
        self.d.ctrl[:] = self.queue.popleft()+BIAS
        mj.mj_step(M, self.d, nstep=SUB)
        mj.mj_forward(M, self.d)
        self.peak_q = max(self.peak_q, float(np.max(np.abs(self.d.qpos))))
        self.peak_rate = max(self.peak_rate, float(np.max(np.abs(self.cmd-prev)))/DT)
        if (not np.isfinite(self.d.qpos).all() or self.peak_q > 2.0 or
                self.peak_rate > RATE+1e-8 or np.max(np.abs(self.cmd)) > LIMIT+1e-8):
            raise ValueError("plant or command limit violation")


def evaluate_image(im, color):
    """Final observation only: locate black TCP outline and compare to visible goal."""
    seen = detect(im, color)
    if not seen:
        return None
    a = np.asarray(im)
    r, c = np.nonzero((a == [36, 45, 54]).all(axis=2))
    if len(c) == 0:
        return None
    from vision import BASELINE, CENTER
    xy = [(BASELINE-(r.min()+r.max())/2)/1000, ((c.min()+c.max())/2-CENTER)/1000]
    return round(float(np.linalg.norm(np.subtract(xy, next(iter(seen.values()))))*1000), 4)
