"""Offline 2R reference-switch ablation. MuJoCo 3.3.7, NumPy 2.2.6. No hardware."""
from pathlib import Path
import numpy as np
import mujoco as mj
import hashlib, csv, platform, sys
root = Path(__file__).resolve().parent
model = mj.MjModel.from_xml_path(str(root / 'arm.xml'))
assert abs(model.opt.timestep - .002) < 1e-10
start_target = np.array([.80, -.65])
change = np.array([-.32, .12])
def endpoint(q):
    d = mj.MjData(model)
    d.qpos[:] = q
    mj.mj_forward(model, d)
    return d.site("tcp").xpos.copy()
def simulate(switch, delay, anchor, wait):
    d = mj.MjData(model)
    cmd = np.zeros(2)
    errors = []
    for k in range(switch+251):
        mj.mj_forward(model, d)
        if k == switch:
            true_q = d.qpos.copy()+change
            actual_goal = endpoint(true_q)
            new_target = true_q if anchor else start_target + change
        if k >= switch:
            errors.append(1000*np.linalg.norm(d.site("tcp").xpos-actual_goal))
        if k < switch or not wait or k-switch >= delay:
            target = start_target if k < switch else new_target
            cmd += np.clip(target-cmd, -.009, .009)
        d.ctrl[:] = cmd
        mj.mj_step(model, d, nstep=5)
    return np.array(errors)
def main():
    print("Environment",platform.system(),sys.version.split()[0],mj.__version__,np.__version__)
    for f in ['compare.py','arm.xml']:
        print(f,hashlib.sha256((root/f).read_bytes()).hexdigest())
    rows = []
    for label,anchor,wait in [('A',0,1),('B',1,1),('C',0,0),('D',1,0)]:
        group=[]
        for switch in [25,35,45,55,65,75]:
            for delay in [0,10,20,40,80,160]:
                e=simulate(switch,delay,anchor,wait)
                assert np.all(np.isfinite(e))
                item=[label,switch*10,delay*10,e[70],e[250],e[:100].mean()]
                rows.append(item)
                group.append(item[3:])
        print(label,"mean @700ms, @2500ms, first second",np.mean(group,axis=0).round(4))
    with (root/'metrics.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['variant','switch_ms','delay_ms','error_700ms_mm','error_2500ms_mm','mean_first_s_mm'])
        writer.writerows(rows)
    for key in 'BD':
        print(key,'@700ms across delays',np.mean(np.array([r[3] for r in rows if r[0]==key]).reshape(6,6),axis=0).round(4))
    assert len(rows)==144
if __name__=='__main__':
    main()