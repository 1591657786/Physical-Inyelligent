# 生成图片测试

让一台单关节摄影臂分别转到 −5°、0°、+5°，用臂端相机拍同一个包装盒。先验证 Linux 能否在没有桌面和独立显卡的情况下完成仿真、渲染和保存图片。模型内嵌在 Python 脚本里，暂时不需要 LeRobot、VLA 权重或真实硬件。

## 最快上手 · VirtualBox 光盘

适用于 Ubuntu Desktop 24.04、x86_64、Python 3.12。光盘包含 Git 仓库、Python 安装包、OSMesa 和 LLVM。安装写入当前用户的家目录，无需联网或 sudo。请在家目录预留约 700 MB 空间。

1. 启动已安装好的 Ubuntu。在虚拟机窗口的「设备 → 分配光驱（光驱）→ 选择虚拟盘文件」里选择 Windows 上的 `生成图片测试.iso`。如果没有光驱，先关机，在「设置 → 存储」添加光驱并选中该文件。让系统从原来的硬盘启动。
2. 在 Ubuntu 文件管理器里点开 **MJCPU** 光盘，右击空白处，选择「在终端打开」。运行下面一行。若终端已在其他位置，也可执行 `bash "/media/$USER/MJCPU/start.sh"`。

```bash
bash ./start.sh
```

3. 等到提示后台进程已启动，再执行下面两行。安装完成后可以弹出光盘。

```bash
cd ~/生成图片测试
cat render.log
```

日志出现 `OSMesa | llvmpipe` 表示正在使用 CPU。末行出现 `OK  3 PNG  640x480` 表示三张图片均已保存。若只看到部分日志，过几秒再运行 `cat render.log`。在 Ubuntu 文件管理器中打开「主目录 → 生成图片测试 → images」即可查看。

| 文件 | 关节角度 | 预期画面 |
| --- | ---: | --- |
| `images/start.png` | −5° | 包装盒在左边 |
| `images/middle.png` | 0° | 包装盒居中 |
| `images/end.png` | +5° | 包装盒在右边 |

## 再次运行

```bash
cd ~/生成图片测试
bash run.sh
```

`run.sh` 清除进程的显示环境变量，通过 `nohup` 后台启动。任务拍完三张照片会自动退出。运行期间请保持虚拟机开机。每次重新运行都会覆盖同名图片和日志。查看本次日志末行确认成功。光盘安装使用项目内的 Mesa，重跑时请用 `bash run.sh`。

## 只拿到源码时联网安装

已用光盘安装可跳过本节。将仓库放在 Ubuntu 的家目录，或在已有项目目录中从安装依赖开始执行。若拿到的是 Git bundle，可在安装 Git 后用 `git clone /实际路径/生成图片测试.bundle ~/生成图片测试` 恢复仓库。

```bash
sudo apt update
sudo apt install -y git python3-venv libosmesa6 libgl1
cd ~/生成图片测试
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
bash run.sh
```

## 修改与排错

- 第一次练习可以把 `生成图片测试.py` 顶部的 `SWING_DEG = 5.0` 改成 `8.0`，再运行。比较左右两张照片中盒子离画面边缘还有多远。
- 若提示目录已经存在，安装程序会停止并保留原文件。已装好时直接用 `bash run.sh`。若上次安装中断，先在文件管理器里把原目录改名备份，再从光盘重新安装。
- 若日志提示缺少 `libOSMesa` 或 `libLLVM`，先确认系统是 Ubuntu 24.04 x86_64，且使用了 `bash run.sh`。联网环境可执行 `sudo apt install libosmesa6 libgl1`。
- 若想查看提交记录，在项目目录执行 `git log -1 --oneline`。若系统尚未安装 Git，执行 `sudo apt install git`。图片、日志和虚拟环境均已设为忽略。仓库保留本地提交历史，未配置远端。

## 原理与参考

位置伺服器带动关节，每个角度仿真 1 秒后再拍照。脚本在加载 MuJoCo 前选择 OSMesa，通过 Mesa 的 llvmpipe 在 CPU 上渲染，并检查渲染器名称、实际角度和画面是否为纯色。控制目标由脚本给出。

- [MuJoCo 3.3.7 的 Linux 离屏渲染说明](https://mujoco.readthedocs.io/en/3.3.7/programming/index.html#using-opengl)
- [MuJoCo Python 接口](https://mujoco.readthedocs.io/en/3.3.7/python.html)
- [Mesa 软件渲染环境变量](https://docs.mesa3d.org/envvars.html)
