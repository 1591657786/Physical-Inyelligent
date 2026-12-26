# ArmTwin · 两关节机械臂数字孪生

一套离线 MuJoCo 实验，用于分开验证执行延迟、闭环反馈和相对改令。仿真每 2 ms 积分一次，每 10 ms 更新一次位置指令。运行时仅使用 CPU，无需窗口、摄像头、云端密钥或机械臂。

[查看实验结果](results/README.md) · [查看研究报告](../reports/) · [真实日志准备清单](real-log-checklist.md)

## 运行全部实验

使用 Python 3.12。克隆仓库后，在 `arm-twin` 目录打开终端。Windows 与 Linux 的虚拟环境应分开创建。

### Ubuntu 24.04 或 WSL2

如系统缺少 `venv`，可先安装 `python3-venv`。下列命令在 Ubuntu 终端执行。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
bash run.sh
```

`run.sh` 优先使用本目录的 Linux 虚拟环境，其次使用当前的 `python3`。如果在 Windows 挂载目录内已按上面步骤装好 WSL 依赖，且发行版名为 `Ubuntu-24.04`，也可以双击 `run-wsl.cmd` 启动。

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

## 怎样确认结果

最后一行应为 `PASS all three offline experiments`。每次运行生成单独的 `runs/trial-…/` 目录，保存本次脚本、模型、输入、七张结果表和 `run.log`。这些临时目录已加入 Git 忽略规则。

默认使用两份存档输入。想从随机种子 2026 开始重新生成，在上面的运行命令末尾加 `--regenerate`。程序会额外核对两份合成日志，仓库的 `data/` 与 `results/` 保持原样。运行器逐表检查列名、行数、组别及数值，输入绝对容差为 10⁻⁹，输出为 10⁻⁶，单位随列名而定。比较失败时进程返回非零状态。

| 顺序 | 脚本 | 输入与输出 |
| --- | --- | --- |
| 01 | [replay.py](src/replay.py) | 在 [calibration.csv](data/calibration.csv) 上搜索固定延迟，用 [holdout.csv](data/holdout.csv) 验证。输出 `fit.csv` 和 `errors.csv`。 |
| 02 | [loop.py](src/loop.py) | 从本次 `fit.csv` 读取最优延迟。先比较积分反馈开关，再换目标验证孪生偏置，输出四份轨迹。 |
| 03 | [compare.py](src/compare.py) | 使用同一 [arm.xml](src/arm.xml)，独立测试四种改令方式。输出 `metrics.csv`。 |

如需单独重跑某个脚本，在首次运行生成的 `trial-…` 目录中使用同一 Python 环境执行。该目录已备齐所有依赖数据，重跑会覆盖其中的同名结果。

## 可选工具

- [重画延迟图](tools/plot_delay.py)需要额外安装 Pillow。运行 `python tools/plot_delay.py` 后生成 `runs/delay-calibration.png`。用 `--input` 指定另一次运行的目录。默认使用 Windows 微软雅黑，在 Linux 上可用 `--font`、`--bold` 指定可读的中文字体文件。图中范围和注释适用于本例的固定设置。
- [WSL2 CUDA 自检](tools/check_cuda.py)通过 `python3 tools/check_cuda.py` 单独运行，要求 WSL 已提供 `/usr/lib/wsl/lib/libcuda.so.1` 和兼容的 NVIDIA GPU。程序校验 256 个整数的乘二结果，仅检验驱动计算通路。

## 模型和输入约定

两个关节绕竖直轴旋转，连杆长 0.25 m 和 0.20 m。输入日志中的 `t_s` 是采样秒数，`u1_rad`、`u2_rad` 是目标角，`q1_rad`、`q2_rad` 是观测角，`x_m`、`y_m` 是工具中心点的平面坐标。每行先观测状态，再发出该行指令。模型从静止零位开始，逐步回放命令，观测值只用于计算误差。

延迟回放参考 [Narcissus 项目](https://jin-cao-tma.github.io/narcissus/) 的思路。这里采用自建简化模型和合成数据，未覆盖接触、夹爪、视觉或真实控制器。
