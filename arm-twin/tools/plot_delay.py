"""Redraw the fixed-scale delay figure from the supplied demo. Requires Pillow."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--input", type=Path, default=root / "results/01-delay")
parser.add_argument("--font", type=Path, default=Path("C:/Windows/Fonts/msyh.ttc"))
parser.add_argument("--bold", type=Path, default=Path("C:/Windows/Fonts/msyhbd.ttc"))
args = parser.parse_args()
if not args.font.is_file() or not args.bold.is_file():
    parser.error("Provide Chinese font paths with --font and --bold")
base = args.input
target = root / "runs/delay-calibration.png"
target.parent.mkdir(exist_ok=True)

fit,err=[np.loadtxt(base/(f+".csv"),skiprows=1,delimiter=",").T for f in ("fit","errors")]
best = int(fit[0, np.argmin(fit[1])])
S=2
ink="#152849";muted="#465a72";teal="#007D72";orange="#C35429";div="#d8e1eb"
im=Image.new("RGB",(1400*S,620*S),"#f3f6fb")
d=ImageDraw.Draw(im)
def box(coords,fill,rad=0):
    d.rounded_rectangle(tuple(int(v*S) for v in coords),radius=S*rad,fill=fill)
def line(pts,c=div,w=1):
    d.line([(round(x*S),round(y*S)) for x,y in pts],fill=c,width=int(S*w),joint="curve")
def label(x,y,t,size=18,c=ink,bold=False,anchor="lm"):
    f = ImageFont.truetype(str(args.bold if bold else args.font), S*size)
    d.text((x*S,y*S),t,fill=c,font=f,anchor=anchor)
label(38,52,"从指令回放到延迟校准",34,ink,True)
label(1360,56,"MuJoCo   /   两关节机械臂   /   合成数据",19,muted,False,"rm")
box((35,105,565,548),"white",18)
box((585,105,1365,548),"white",18)
label(60,145,"01    校准轨迹",23,ink,True)
label(610,145,"02    留出轨迹",23,ink,True)
label(60,187,"关节角均方根误差  (rad)",18,muted)
label(610,187,"工具中心点位置误差  (mm)",18,muted)
label(1090,187,"●  校准前",17,orange,True)
label(1220,187,"●  校准后",17,teal,True)
for j,(l,r,mx,my,ys) in enumerate([(126,524,120,.08,np.arange(5)*.02),(660,1322,6,50,range(0,51,10))]):
    x=lambda v:l+(r-l)*v/mx
    y=lambda v:431-195*v/my
    for val in ys:
        line([(l,y(val)),(r,y(val))])
        label(l-12,y(val),f"{val:g}",15,muted,False,"rm")
    for k in range(7):
        label(x(mx*k/6),454,str(int(mx*k/6)),15,muted,False,"mm")
    if j==0:
        line([(x(t),y(v)) for t,v in zip(*fit)],ink,3)
        for t,v in zip(*fit):
            a,b=x(t),y(v)
            rad=6 if t==best else 4
            box((a-rad,b-rad,a+rad,b+rad),teal if t==best else ink,rad)
        label(x(best),y(.016),f"{best} ms",18,teal,True,"mm")
        label(325,502,"候选延迟  (ms)",17,muted,False,"mm")
    else:
        for arr,c in zip(err[1:],(orange,teal)):
            line([(x(t),y(v)) for t,v in zip(err[0],arr)],c,2)
        label(990,502,"时间  (s)",17,muted,False,"mm")
label(38,581,"模拟注入 40 ms 固定延迟，另加微小偏置与测量噪声。两段轨迹分开拟合和验证，结果仅用于说明方法。",18,muted)
im.resize((1400,620),Image.Resampling.LANCZOS).save(target)
print(target)
