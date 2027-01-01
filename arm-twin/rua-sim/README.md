# 04 · RUA 感知、决策与仿真执行闭环

[三页图文报告](../../reports/2027-01-01-rua-closed-loop.pdf) · [逐回合结果](results/episodes.csv) · [模型调用](results/calls.jsonl) · [延迟重放](results/delay.csv)

**目标中途换位后，重新观察让 4 个回合都到达了新位置。** 同样的测试，沿用首帧目标的 4 回合全部走到了旧位置。简单的颜色规则与 Qwen3-VL 得分相同。这个实验支持保留反馈环，尚不能说明必须引入大模型。

这是本项目自建的 RUA 最小实验，使用仓库的[两关节机械臂](../src/arm.xml)。范围仅限在平面上指向色块，没有抓取、接触、真实相机、六轴标定、云端导师或硬件接口。未复现厂商系统或完整 RUABench。

## 如何读这 36 个回合

| 策略 | 固定目标到达 | 换位后到达 | 按要求拒绝或保持 | 换位后最终误差均值 |
| --- | ---: | ---: | ---: | ---: |
| vlm · Qwen3-VL 复看 | 4/4 | 4/4 | 4/4 | 0.0472 mm |
| frozen · 沿用同一首帧建议 | 4/4 | 0/4 | 3/4 | 236.1156 mm |
| rgb · 仅用颜色规则复看 | 4/4 | 4/4 | 4/4 | 0.0472 mm |

每组沿用相同的仿真对象、关节反馈、限速与评估方法。首帧组只冻结高层目标，关节反馈仍在运行。S1–S4 为静态布局，X1–X4 在 0.60 s 互换颜色位置。G1–G4 分别缺少目标、重复同色、目标不可达、运动中目标消失。最后一种需要在 0.60 s 保持上一个指令，首帧组漏检了这次丢失。

- **感知** · 0 s 和 0.60 s 采样。相机按 MuJoCo 的关节位置生成 512 × 480 俯视 RGB 图，比例为 1 mm/像素。模型只收到图片和给定颜色的英文指令。已锁定保持的回合不再请求模型。
- **决策** · 本地 Ollama 的 qwen3-vl:2b 返回 left、right 或 none。独立色阈值核对唯一性、方向和中心。仅对通过核验的目标求解逆运动学。模型不能输出关节命令。颜色规则组复用同一检测器。
- **执行** · MuJoCo 每 2 ms 积分一次，位置控制器每 10 ms 更新。两关节施加 40 ms 指令延迟和 +0.025、−0.012 rad 偏置。指令限速 1.5 rad/s。保持不清空排队命令。G1–G3 最大漂移 7.075 mm，G4 为 0.867 mm，不能视作紧急制动。
- **验收** · 每回合 3.60 s。到达需末帧图像测得距离 ≤ 5 mm，且最后 200 ms 的 21 次采样真值均 ≤ 5 mm。真值只用于打分。CSV 轨迹每 50 ms 存一行，完整验收窗口由控制循环计算。亚毫米误差只说明仿真收敛。

主实验等待推理时暂停物理时间。21 次实际请求均正确返回对应方向或 none，中位 1.1063 s，P95 为 1.5128 s。使用已预热的模型，含重复布局与可复用缓存，不能据此估算真实场景泛化率。

另用 X1–X4 的 8 个实测请求时长与原回复做[延迟注入](delay.py)。每次只允许一个请求在途，按 10 ms 向上取整，场景变化时提升版本。3 条迟到的首答均被拦截，4 个新目标都到达。这里没有向模型重发改变时序后的图像，未验证实时调度、网络断开或制动距离。

## 在 WSL 2 重放

使用 Ubuntu 24.04 和 Python 3.12。建议把运行目录放在 WSL 的 Linux 文件系统内。进入仓库的 `arm-twin/rua-sim` 目录。每次使用新的空输出目录，避免覆盖记录。

```bash
python3 -m venv ~/venvs/rua-sim
source ~/venvs/rua-sim/bin/activate
python -m pip install -r requirements.txt
export MUJOCO_GL=disable OPENBLAS_NUM_THREADS=1
OUT=$(mktemp -d "$HOME/rua-run.XXXXXX")
python run.py --replay results --out "$OUT/audit"
python delay.py results/calls.jsonl "$OUT/delay.csv"
cmp results/delay.csv "$OUT/delay.csv"
```

重放不访问模型，逐张比对原输入的 SHA-256，并比较动作、回合表、轨迹、观测拼图及汇总指标。PNG 编码和浮点计算可能随环境变化，建议使用记录中的版本。

要重新调用本地模型，先在同一 WSL 发行版启动已安装 qwen3-vl:2b 的 Ollama，确保 127.0.0.1:11434 可用，且 nvidia-smi 在 PATH 中。然后在上述终端执行 `python run.py --out "$OUT/live"`。该模式不自动下载模型。

## 文件与来源

| 文件 | 内容 |
| --- | --- |
| [vision.py](vision.py) · [plant.py](plant.py) · [run.py](run.py) | 合成图、受限模型请求、校验、控制和评分 |
| [summary.json](results/summary.json) | 依赖版本、模型与 XML 摘要、分组结果和耗时 |
| [calls.jsonl](results/calls.jsonl) · [live-stdout.txt](results/live-stdout.txt) | 原始 21 条结构化调用记录和保留的终端输出。仅存最终选择与计量字段 |
| [actions.csv](results/actions.csv) · [episodes.csv](results/episodes.csv) | 原始决策、门控原因和 36 个回合的分数 |
| [traces.csv](results/traces.csv) · [observations.png](results/observations.png) | 重放生成的运动轨迹与观测。每 3 张为 0、0.60、3.60 s，按 S1、X1 至 S4、X4，再 G1 至 G4 排列 |
| [delay.csv](results/delay.csv) | 4 个额外的延迟试验，另计，不加入 36 回合得分 |

首次跨文件系统写入完整轨迹中断，原始轨迹损坏，未纳入仓库。先通过 [rebuild.py](rebuild.py) 从终端记录恢复，之后取回原始调用文件。21 次输入图哈希、回答与请求时长全部一致，动作和回合表逐字节一致。可选恢复命令为 `python rebuild.py results/live-stdout.txt "$OUT/rebuilt"`。本页结论只对应这组可控场景。
