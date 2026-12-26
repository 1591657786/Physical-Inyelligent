"""Two simulated 2R arms. No hardware I/O. Run after replay.py."""
import numpy as np
import mujoco as mj
from replay import ROOT, MODEL, DT, STEPS

def run(use_feedback, fitted_delay, validation=False, twin_offset=0.):
    plant = mj.MjData(MODEL)
    twin = mj.MjData(MODEL)
    goal = np.array([-.32, .8]) if validation else np.array([.42, -.6])
    ref = mj.MjData(MODEL)
    ref.qpos[:] = goal
    mj.mj_forward(MODEL, ref)
    target_xy = ref.site("tcp").xpos[:2].copy()
    delta = np.zeros(2)
    commands = []
    log = []
    for k in range(600):
        for state in (plant, twin):
            mj.mj_forward(MODEL, state)
        # Only the simulated measured angles are available to the outer loop.
        measured = plant.qpos.copy()
        if use_feedback:
            delta = np.clip(delta + 1.3*DT*(goal - measured), -.06, .06)
        commands.append(goal + delta)
        xy = plant.site("tcp").xpos[:2]
        tracking = np.linalg.norm(xy - target_xy) * 1000
        mismatch = np.linalg.norm(xy - twin.site("tcp").xpos[:2]) * 1000
        log.append([k*DT, *measured, *commands[-1], tracking, mismatch, *twin.qpos])
        # Offset appears after 2 s in development, persists through validation.
        bias = np.array([.025, -.012]) if validation or k >= 200 else np.zeros(2)
        plant.ctrl[:] = (commands[k-4] if k >= 4 else np.zeros(2)) + bias
        twin.ctrl[:] = (commands[k-fitted_delay] if k >= fitted_delay else 0.) + twin_offset
        for state in (plant, twin):
            mj.mj_step(MODEL, state, nstep=STEPS)
    return np.array(log)

if __name__ == "__main__":
    data = np.loadtxt(ROOT/"fit.csv", delimiter=",", skiprows=1)
    lag = round(data[data[:,1].argmin(),0] / (1000*DT))
    print("Shadow twin delay from calibration:", lag*10, "ms")
    def report(tag, log):
        np.savetxt(ROOT/(tag+".csv"), log, delimiter=",", fmt="%.7f",
                   header="t_s,q1_rad,q2_rad,u1_rad,u2_rad,target_error_mm,twin_gap_mm,twin_q1_rad,twin_q2_rad", comments="")
        print(f"{tag}: final 1 s mean target error {log[-100:,5].mean():.3f} mm, "
              f"twin gap {log[-100:,6].mean():.3f} mm")
    report("baseline", run(False, lag))
    dev = run(True, lag)
    report("corrected", dev)
    # At rest in this horizontal, unloaded model, the residual estimates a
    # constant joint bias. This assumption need not hold on a physical arm.
    estimate = (dev[-100:,1:3] - dev[-100:,7:9]).mean(axis=0)
    print("Estimated servo offsets [rad]:", estimate.round(6))
    before = run(True, lag, validation=True)
    after = run(True, lag, validation=True, twin_offset=estimate)
    report("new_goal_before", before)
    report("new_goal_after", after)
    # Shadow changes must not alter the plant or its controller.
    np.testing.assert_allclose(before[:,:6], after[:,:6], atol=1e-10)
    if after[-100:,6].mean() >= before[-100:,6].mean():
        raise RuntimeError("Expected the fitted offset to improve this synthetic test")
