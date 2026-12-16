"""用 Linux CPU 模拟摄影臂横摇，保存镜头在三个时刻拍到的画面。"""

import math
import os
from pathlib import Path

# 必须在导入 MuJoCo 和 PyOpenGL 之前选择离屏后端。只影响这个进程。
os.environ["MUJOCO_GL"] = "osmesa"
os.environ["PYOPENGL_PLATFORM"] = "osmesa"
os.environ["LIBGL_ALWAYS_SOFTWARE"] = "1"
os.environ["GALLIUM_DRIVER"] = "llvmpipe"

import mujoco
from OpenGL import GL
from PIL import Image

OUTPUT = Path(__file__).resolve().parent / "images"
SWING_DEG = 5.0  # 单侧摆角，单位为度
MODEL = """
<mujoco model="camera_arm">
  <compiler angle="degree" autolimits="true"/>
  <visual><global offwidth="640" offheight="480"/></visual>
  <option timestep="0.002" integrator="implicitfast"/>
  <worldbody>
    <light pos="0 -0.35 1" dir="0 0.3 -1"/>
    <geom type="plane" size="1 1 0.01" rgba=".72 .73 .70 1"/>
    <geom type="cylinder" pos="0 -0.62 0.092" size=".045 .092" rgba=".17 .24 .27 1"/>
    <body name="product" pos="0 0 0.12">
      <geom name="box" type="box" size=".052 .041 .085" rgba=".06 .49 .48 1"/>
      <geom type="box" pos="0 -.0415 .014" size=".039 .0005 .022" rgba="1 .83 .47 1"/>
    </body>
    <geom type="cylinder" pos="0 0 .0175" size=".09 .0175" rgba=".23 .31 .30 1"/>
    <body name="arm" pos="0 -.62 .2">
      <joint name="yaw" type="hinge" axis="0 0 1" range="-25 25" damping=".12"/>
      <geom type="capsule" fromto="0 0 0 0 .30 0" size=".014" mass=".15"/>
      <geom type="box" pos="0 .30 -.04" size=".025 .018 .045" mass=".08"/>
      <camera name="lens" pos="0 .32 -.08" xyaxes="1 0 0 0 0 1" fovy="50"/>
    </body>
  </worldbody>
  <actuator>
    <position joint="yaw" kp="15" kv=".7" ctrlrange="-.44 .44"/>
  </actuator>
</mujoco>
"""


def main():
    model = mujoco.MjModel.from_xml_string(MODEL)
    data = mujoco.MjData(model)
    OUTPUT.mkdir(exist_ok=True)

    # 位置伺服器依次转到三个目标角度，每次留 1 秒仿真时间让关节稳定。
    with mujoco.Renderer(model, height=480, width=640) as renderer:
        device = (GL.glGetString(GL.GL_RENDERER) or b"").decode(errors="replace")
        print(f"MuJoCo {mujoco.__version__} | OSMesa | {device}", flush=True)
        if "llvmpipe" not in device.lower():
            raise RuntimeError("未检测到 llvmpipe，请检查 Ubuntu 的 Mesa 软件包。")

        for name, angle in [("start", -SWING_DEG), ("middle", 0), ("end", SWING_DEG)]:
            data.ctrl[0] = math.radians(angle)
            mujoco.mj_step(model, data, nstep=round(1 / model.opt.timestep))
            mujoco.mj_forward(model, data)
            actual = math.degrees(data.qpos[0])
            if not math.isclose(actual, angle, abs_tol=0.1):
                raise RuntimeError(f"关节未到位，目标 {angle}°，实测 {actual:.2f}°")

            renderer.update_scene(data, camera="lens")
            frame = renderer.render()
            if frame.min() == frame.max():
                raise RuntimeError(f"{name} 是纯色图，请检查相机和渲染环境。")
            path = OUTPUT / f"{name}.png"
            Image.fromarray(frame).save(path)
            print(f"{actual:+.2f}°  {path}", flush=True)

    print("OK  3 PNG  640x480", flush=True)


if __name__ == "__main__":
    main()
