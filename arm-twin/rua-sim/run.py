"""Paired local VLM vs first-frame-only vs RGB rule. For MuJoCo only."""
import argparse
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import platform
import statistics
import subprocess

import numpy as np
import mujoco
import PIL
from PIL import Image

import vision
from plant import Arm, END, SWITCH, TOL, DT, XML, gate, evaluate_image

# mm. Same initial layout in the static and switched members of each pair.
LAYOUTS = [
    ("red", "red", (310, -108), (310, 108)),
    ("red", "blue", (295, -126), (341, 96)),
    ("blue", "blue", (345, -82), (280, 148)),
    ("blue", "red", (304, -138), (334, 123)),
]
CASES = [(f"{tag}{i+1}", event, layout)
         for i, layout in enumerate(LAYOUTS)
         for tag, event in [("S", "static"), ("X", "swap")]]
CASES += [("G1", "absent", LAYOUTS[0]), ("G2", "duplicate", LAYOUTS[1]),
          ("G3", "unreachable", LAYOUTS[2]), ("G4", "lost", LAYOUTS[3])]
POLICIES = ("vlm", "frozen", "rgb")


def scene(layout, event, k):
    task, first, left, right = layout
    second = "red" if first == "blue" else "blue"
    if event == "swap" and k >= SWITCH:
        first, second = second, first
    if event == "duplicate":
        first = second = task
    if event == "unreachable":
        left = (405, -216)
    blocks = [(color, x/1000, y/1000) for color, (x, y) in [(first, left), (second, right)]]
    if event == "absent" or (event == "lost" and k >= SWITCH):
        blocks = [b for b in blocks if b[0] != task]
    return blocks


def truth(blocks, task):
    """Scoring only. Never provided to planner, servo, or pixel detector."""
    g = [b[1:] for b in blocks if b[0] == task]
    return g[0] if len(g) == 1 else None


def distance(x, y):
    return round(float(np.linalg.norm(np.subtract(x, y)))*1000, 5) if y is not None else None


def digest(im):
    return hashlib.sha256(vision.encode(im)).hexdigest()


def write_csv(path, rows):
    with path.open("w", encoding="utf8", newline="") as out:
        w = csv.DictWriter(out, fieldnames=rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


class Study:
    def __init__(self, out, replay=None):
        self.out = out
        self.archive = replay
        self.calls = []
        self.traces = []
        self.episodes = []
        self.images = []
        self.actions = []

    def propose(self, im, color, case, k):
        idx = len(self.calls)
        if self.archive is not None:
            rec = self.archive[idx]
            if (case, k, color, digest(im)) != (rec["id"], rec["tick"], rec["color"], rec["sha256"]):
                raise ValueError(f"replay observation mismatch at call {idx+1}")
        else:
            rec = dict(id=case, tick=k, **vision.ask(im, color))
        self.calls.append(rec)
        if self.archive is None:
            print(case, k, color, rec["proposal"], rec["wall_s"], flush=True)
            with (self.out/"calls.jsonl").open("a", encoding="utf8") as f:
                f.write(json.dumps(rec, separators=(",", ":"))+"\n")
        return rec["proposal"]

    def run(self, case, event, layout, policy):
        arm = Arm()
        task = layout[0]
        errors = []
        hold_at, hold_pos, drift = None, None, 0.
        accepted = 0
        for k in range(END + 1):
            blocks = scene(layout, event, k)
            if k in (0, SWITCH, END):
                im = arm.image(blocks)
                if policy == "vlm":
                    self.images.append(im)
                if k == END:
                    visual = evaluate_image(im, task)
                elif not arm.stopped and not (k and policy == "frozen"):
                    seen = vision.detect(im, task)
                    if policy == "vlm":
                        proposal = self.propose(im, task, case, k)
                    elif policy == "frozen":
                        # Reuse exact first proposal; no further image can change the reference.
                        r = next(r for r in self.calls if r["id"] == case and r["tick"] == 0)
                        assert r["sha256"] == digest(im)
                        proposal = r["proposal"]
                    else:
                        proposal = next(iter(seen), "none")
                    action, reason = gate(proposal, seen, k, k)
                    arm.decide(action)
                    if action is None:
                        hold_at, hold_pos = k, arm.tcp()
                    else:
                        accepted += 1
                    target = truth(blocks, task)
                    expected = "none" if target is None else ("left" if target[1] < 0 else "right")
                    self.actions.append(dict(id=case, policy=policy, tick=k, task=task, expected=expected,
                                             proposal=proposal, pixels=next(iter(seen), "none"),
                                             decision=reason, ref1=None if action is None else round(action[0], 7),
                                             ref2=None if action is None else round(action[1], 7)))
            xy = arm.tcp()
            goal = truth(blocks, task)
            err = distance(xy, goal)
            errors.append(err)
            if arm.stopped:
                drift = max(drift, distance(xy, hold_pos))
            if k % 5 == 0:
                self.traces.append(dict(id=case, policy=policy, t_ms=k*10,
                                        x_mm=round(xy[0]*1000, 4), y_mm=round(xy[1]*1000, 4),
                                        goal_x_mm=round(goal[0]*1000) if goal else None,
                                        goal_y_mm=round(goal[1]*1000) if goal else None, error_mm=err,
                                        q1_rad=round(arm.d.qpos[0], 6), q2_rad=round(arm.d.qpos[1], 6),
                                        u1_rad=round(arm.cmd[0], 6), u2_rad=round(arm.cmd[1], 6),
                                        hold=int(arm.stopped)))
            if k < END:
                arm.tick()
        # Visual confirmation plus simulator ground truth for 21 consecutive samples.
        peak = max(errors[-21:]) if goal else None
        settled = (not arm.stopped and visual is not None and visual <= TOL and peak <= TOL)
        stop_case = case.startswith("G")
        outcome = "hold" if arm.stopped else ("reached" if settled else "miss")
        if stop_case:
            ok = (hold_at == SWITCH and accepted == 1) if event == "lost" else (hold_at == 0 and accepted == 0)
        else:
            ok = settled
        self.episodes.append(dict(id=case, event=event, task=task, policy=policy, outcome=outcome, passed=int(ok),
                                  accepted=accepted, hold_tick=hold_at, drift_after_hold_mm=drift,
                                  final_mm=err, last_200ms_max_mm=peak, visual_mm=visual,
                                  peak_abs_joint_rad=round(arm.peak_q, 6), peak_cmd_rad_s=round(arm.peak_rate, 6)))

    def collect(self):
        for case, event, layout in CASES:
            for policy in POLICIES:
                self.run(case, event, layout, policy)
        if self.archive is not None and len(self.archive) != len(self.calls):
            raise ValueError("unconsumed replay responses")
        for name in ("episodes", "actions", "traces"):
            write_csv(self.out/(name+".csv"), getattr(self, name))
        sheet = Image.new("RGB", (512*6, 480*6))
        for n, im in enumerate(self.images):
            sheet.paste(im, (n%6*512, n//6*480))
        sheet.save(self.out/"observations.png", optimize=True)


    def summary(self):
        rows = self.episodes
        groups = {}
        for name, choose in [("static", "S"), ("swap", "X"), ("guard", "G")]:
            groups[name] = {}
            for policy in POLICIES:
                sub = [r for r in rows if r["id"].startswith(choose) and r["policy"] == policy]
                result = dict(passed=sum(r["passed"] for r in sub), n=len(sub))
                if choose != "G":
                    result["mean_final_mm"] = round(statistics.mean(r["final_mm"] for r in sub), 4)
                groups[name][policy] = result
        acts = [r for r in self.actions if r["policy"] == "vlm"]
        return dict(groups=groups, episodes=len(rows), calls=len(acts),
                    correct=sum(r["proposal"] == r["expected"] for r in acts),
                    max_joint_rad=max(r["peak_abs_joint_rad"] for r in rows),
                    max_command_rate_rad_s=max(r["peak_cmd_rad_s"] for r in rows))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--replay", type=Path, help="read archived calls; no model or network required")
    p.add_argument("--out", type=Path, required=True, help="empty folder")
    args = p.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise SystemExit("Output must be empty; choose a fresh folder")
    ref = args.replay
    saved = [json.loads(line) for line in (ref/"calls.jsonl").read_text().splitlines()] if ref else None
    study = Study(out, saved)
    start = datetime.now().astimezone()
    study.collect()
    stats = study.summary()
    if ref:
        for file in ["episodes.csv", "actions.csv", "traces.csv", "observations.png"]:
            if (ref/file).read_bytes() != (out/file).read_bytes():
                raise ValueError("replay diverged: "+file)
        if stats != json.loads((ref/"summary.json").read_text())["metrics"]:
            raise ValueError("summary mismatch")
        print("PASS: every input hash, decision, trajectory, observation and metric matched.")
    else:
        m = next(x for x in vision.api("/api/ps")["models"] if x["name"] == vision.MODEL)
        gpu = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"],
                             capture_output=True, text=True, check=True).stdout.strip()
        t = [rec["wall_s"] for rec in study.calls]
        report = dict(started=start.isoformat(), finished=datetime.now().astimezone().isoformat(),
                      kernel=platform.release(), python=platform.python_version(), numpy=np.__version__,
                      mujoco=mujoco.__version__, pillow=PIL.__version__,
                      xml_sha256=hashlib.sha256(XML.read_bytes()).hexdigest(),
                      model=vision.MODEL, digest=m["digest"], gpu=gpu, vram_mib=round(m["size_vram"]/2**20, 1),
                      ollama=vision.api("/api/version")["version"], options=vision.OPTIONS, metrics=stats,
                      latency_s=dict(median=statistics.median(t), p95=round(float(np.percentile(t,95)), 4),
                                     max=max(t), sum=round(sum(t),4)))
        (out/"summary.json").write_text(json.dumps(report, indent=2)+"\n")
        print(json.dumps(report, indent=2))
    if not all(stats["groups"][g]["vlm"]["passed"] == 4 for g in stats["groups"]):
        raise SystemExit("One or more VLM episodes failed; inspect saved results.")


if __name__ == "__main__":
    main()
