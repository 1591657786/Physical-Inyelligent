# Physical-Inyelligent · 机械臂仿真与端侧控制

这里收录机械臂的 MuJoCo 仿真实验、原始数据和具身智能研究报告。先看[最新的视觉闭环实验](arm-twin/rua-sim/)，也可以打开[前三组实验的结果与图表](arm-twin/results/README.md)。想自己跑一遍，可以从[安装与运行](arm-twin/README.md)开始。

## 从拍摄到视觉闭环

| 阶段 | 要回答的问题 | 代码和记录 |
| --- | --- | --- |
| 00 · 离屏渲染 | 没有独立显卡的 Ubuntu 虚拟机能否拍出三张不同视角的图片？ | [生成图片测试](生成图片测试/README.md) |
| 01 · 延迟校准 | 只回放指令，能否估计模拟执行器的固定延迟？ | [回放代码](arm-twin/src/replay.py) · [校准曲线](arm-twin/results/01-delay/delay-calibration.png) |
| 02 · 闭环反馈 | 机械臂到达目标后，孪生预测还会有多大偏差？ | [对照代码](arm-twin/src/loop.py) · [四组轨迹](arm-twin/results/02-feedback/) |
| 03 · 中途改令 | 收到相对位移指令时，用哪个姿态做起点？等待会怎样影响响应？ | [对照代码](arm-twin/src/compare.py) · [144 条记录](arm-twin/results/03-command-switch/metrics.csv) |
| 04 · RUA 视觉闭环 | 色块中途换位，机械臂能否重新选择并到达新目标？ | [实验与复现](arm-twin/rua-sim/) · [36 个回合](arm-twin/rua-sim/results/episodes.csv) · [图文报告](reports/2027-01-01-rua-closed-loop.pdf) |

![对比延迟校准前后的留出轨迹误差](arm-twin/results/01-delay/delay-calibration.png)

在这个两关节仿真中，回放程序识别出预设的 **40 ms** 延迟。换一条轨迹验证，工具中心点的平均位置误差从 **19.20 mm 降到 0.87 mm**。这些数值只适用于随附的合成数据。

## 研究报告

| 报告 | 阅读重点 |
| --- | --- |
| [具身智能技术路线与丁宁论文研读](reports/2026-12-14-embodied-ai-roadmap-ning-ding.pdf) · 22 页 | 分层决策、统一基模与端侧微调的适用条件，丁宁十篇代表作，八周验证方案 |
| [机械臂端侧自主控制 · MotionBrain 1.0 与 HeyCine](reports/2026-12-25-motionbrain-heycine-edge-control.pdf) · 11 页 | CoE-STA 与 ST-WAC 的职责、相对改令与等待。第 8 页对应实验 03 |
| [RUA 机械臂闭环验证](reports/2027-01-01-rua-closed-loop.pdf) · 3 页 | 视觉决策、换位轨迹与实测延迟重放 |

报告中的论文和厂商评测均按原资料标注。仓库实测范围为自建仿真，没有训练或部署上述基础模型，也没有接入真实机械臂。
