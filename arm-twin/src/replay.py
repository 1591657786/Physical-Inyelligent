"""Offline example. Synthetic logs only. No connection to any robot."""
from pathlib import Path
import argparse
import numpy as np
import mujoco as mj

ROOT = Path(__file__).resolve().parent
MODEL = mj.MjModel.from_xml_path(str(ROOT / "arm.xml"))
DT = 0.01
STEPS = round(DT / MODEL.opt.timestep)
assert np.isclose(STEPS * MODEL.opt.timestep, DT)
HEADER = "t_s,u1_rad,u2_rad,q1_rad,q2_rad,x_m,y_m"


def predict(u, lag, plant=False):
    # Observations are taken immediately BEFORE issuing u[k] at time t[k].
    d = mj.MjData(MODEL)
    out = np.empty((len(u), 4))
    for k in range(len(u)):
        mj.mj_forward(MODEL, d)
        out[k, :2] = d.qpos
        out[k, 2:] = d.site("tcp").xpos[:2]
        d.ctrl[:] = u[k-lag] if k >= lag else 0.
        if plant:  # a small, unmodelled servo bias in the synthetic plant
            d.ctrl[:] += [0.002, -0.001]
        mj.mj_step(MODEL, d, nstep=STEPS)
    return out


def generate():
    rng = np.random.default_rng(2026)
    t = np.arange(600) * DT
    for name, w in [("calibration", 2.7), ("holdout", 4.1)]:
        u = np.column_stack([.43*np.sin(w*t), .61*np.sin(.76*w*t)])
        measured = predict(u, 4, plant=True)
        measured += rng.normal(size=measured.shape) * [.001, .001, .0005, .0005]
        np.savetxt(ROOT / (name + ".csv"), np.column_stack([t,u,measured]),
                   fmt="%.9f", header=HEADER, comments="", delimiter=",")


def read_log(name):
    path = ROOT / (name + ".csv")
    with path.open(encoding="utf-8-sig") as f:
        if f.readline().strip() != HEADER:
            raise ValueError("Unexpected columns in " + name)
        a = np.loadtxt(f, delimiter=",", ndmin=2)
    if (a.shape[1] != 7 or len(a) < 30 or not np.isfinite(a).all()
            or not np.allclose(a[:,0], np.arange(len(a))*DT)):
        raise ValueError("Expected finite, synchronized 100 Hz data from t=0")
    return a


def residual(log, lag):
    err = predict(log[:,1:3], lag) - log[:,3:]
    q_rmse = np.sqrt(np.mean(err[:,:2]**2))
    tcp_mm = 1000*np.linalg.norm(err[:,2:], axis=1)
    return q_rmse, tcp_mm


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate", action="store_true", help="replace both demo CSVs")
    if parser.parse_args().generate:
        generate()
    train = read_log("calibration")
    losses = [residual(train, k)[0] for k in range(13)]
    best = int(np.argmin(losses))
    print("Fitted delay (ms):", best*10)
    if best in (0,12):
        print("Boundary solution: check clock alignment and search range.")
    test = read_log("holdout")
    series = [test[:,0]]
    for name, k in [("nominal",0),("fitted",best)]:
        rmse, mm = residual(test,k)
        series.append(mm)
        print(f"{name}: joint RMSE {rmse:.5f} rad, TCP mean {mm.mean():.2f} mm, P95 {np.percentile(mm,95):.2f} mm")
    np.savetxt(ROOT/"errors.csv", np.column_stack(series), delimiter=",", fmt="%.6f",
               header="t_s,nominal_mm,fitted_mm", comments="")
    np.savetxt(ROOT/"fit.csv", np.column_stack([np.arange(13)*10,losses]),
               delimiter=",", fmt=["%d","%.7f"], header="delay_ms,calibration_joint_rmse_rad", comments="")


if __name__ == "__main__":
    main()
