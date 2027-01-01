"""Counterfactual delay injection using real latencies, not another model call."""
import json
import math
import sys
from pathlib import Path

from plant import Arm, DT, END, SWITCH, gate, TOL, evaluate_image
from run import CASES, distance, scene, truth, write_csv
from vision import detect


def check_fail_closed():
    seen = {"left": (.310, -.108)}
    assert gate("right", seen, 1, 1)[1] == "disagreement"
    assert gate("invalid", seen, 1, 1)[1] == "disagreement"
    assert gate("left", seen, 0, 1)[1] == "stale"
    assert gate("left", {}, 1, 1)[1] == "no_unique_marker"
    assert gate("left", {"left": (.405, -.216)}, 1, 1)[1] == "unreachable"


def simulate(case, layout, calls):
    # Calls are launched in order. A busy worker delays the second submission.
    first, second = calls
    arr0 = math.ceil(first["wall_s"]/DT)
    arr1 = max(SWITCH, arr0) + math.ceil(second["wall_s"]/DT)
    schedule = {arr0: (0, first), arr1: (1, second)}
    arm = Arm()
    arm.goal = arm.ref.copy()
    blocked = applied_old = 0
    decisions = []
    task = layout[0]
    errs, last_seen, version = [], None, -1
    for k in range(END+1):
        blocks = scene(layout, "swap", k)
        im = arm.image(blocks)
        visible = detect(im, task)
        if visible != last_seen:
            last_seen = visible
            version += 1
            arm.goal = arm.ref.copy()
        if k in schedule and not arm.stopped:
            sent, rec = schedule[k]
            action, reason = gate(rec["proposal"], visible, sent, version)
            decisions.append(reason)
            if reason == "stale":
                blocked += 1
            else:
                applied_old += int(action is not None and sent != version)
                arm.decide(action)
        errs.append(distance(arm.tcp(), truth(blocks, task)))
        if k != END:
            arm.tick()
    visual = evaluate_image(im, task)
    ok = bool(visual is not None and visual <= TOL and max(errs[-21:]) <= TOL and
              not applied_old and not arm.stopped and len(decisions) == 2 and decisions[-1] == "move")
    return dict(id=case, first_return_ms=arr0*10, switch_ms=SWITCH*10, second_return_ms=arr1*10,
                first_decision=decisions[0] if decisions else "timeout",
                second_decision=decisions[1] if len(decisions)>1 else "timeout",
                stale_blocked=blocked, stale_applied=applied_old, passed=int(ok),
                visual_mm=visual, final_mm=errs[-1], last_200ms_max_mm=max(errs[-21:]))


if __name__ == "__main__":
    check_fail_closed()
    calls = [json.loads(x) for x in Path(sys.argv[1]).read_text().splitlines()]
    rows = [simulate(cid, layout, [r for r in calls if r["id"] == cid])
            for cid, event, layout in CASES if event == "swap"]
    path = Path(sys.argv[2])
    if path.exists():
        raise SystemExit("Refusing to overwrite results.")
    write_csv(path, rows)
    print(path.read_text())
    assert all(r["passed"] for r in rows)
