"""RGB observation and local, schema-constrained high-level proposals."""
import base64
import hashlib
import io
import json
import time
from urllib import request

from PIL import Image, ImageDraw

MODEL = "qwen3-vl:2b"
BASE = "http://127.0.0.1:11434"
HTTP = request.build_opener(request.ProxyHandler({}))
SIDES = ("left", "right", "none")
OPTIONS = dict(num_ctx=4096, temperature=0, seed=41, num_predict=768)
FORM = {"type": "object", "properties": {"target": {"type": "string", "enum": list(SIDES)}},
        "required": ["target"], "additionalProperties": False}
PROMPT = ("Find the {color} square. If exactly one {color} square is visible, "
          "select its side of the image, left or right. If there are zero or two "
          "{color} squares, select none. Ignore the gray arm. Return JSON only.")
COLORS = {"red": "#ed2824", "blue": "#1755df"}
CENTER, BASELINE = 256, 444  # camera: 1 pixel/mm, upward is +x, right is +y


def api(path, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"})
    with HTTP.open(req, timeout=420) as response:
        return json.load(response)


def pixel(point):
    x, y = point
    return round(CENTER + 1000*y), round(BASELINE - 1000*x)


def camera(joints, blocks):
    """Synthetic orthographic camera. Only the plant and renderer see scene state."""
    im = Image.new("RGB", (512, 480), "#f3f6f8")
    pen = ImageDraw.Draw(im)
    p = [pixel(xy) for xy in joints]
    for a, b in zip(p, p[1:]):
        pen.line((a, b), fill="#8697a4", width=21)
        pen.line((a, b), fill="#b4c1ca", width=13)
    for (u, v), r in zip(p, [24, 15, 10]):
        pen.ellipse((u-r, v-r, u+r, v+r), fill="#3b4652")
        pen.ellipse((u-6, v-6, u+6, v+6), fill="#f9fafb")
    # Targets are projected fiducials, not collision bodies. Markers stay visible.
    for color, x, y in blocks:
        u, v = pixel((x, y))
        pen.rectangle((u-27, v-27, u+27, v+27), fill=COLORS[color])
    u, v = p[-1]
    pen.ellipse((u-10, v-10, u+10, v+10), outline="#242d36", width=3)
    pen.ellipse((u-7, v-7, u+7, v+7), outline="white", width=2)
    return im


def encode(im):
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def ask(im, color):
    obs = encode(im)
    meta = {"sha256": hashlib.sha256(obs).hexdigest(), "color": color}
    message = dict(role="user", content=PROMPT.format(color=color),
                   images=[base64.b64encode(obs).decode()])
    t = time.perf_counter()
    try:
        response = api("/api/chat", dict(model=MODEL, messages=[message], options=OPTIONS,
                       stream=False, think=False, format=FORM, keep_alive="8m"))
        meta.update(load_ms=round(response["load_duration"]/1e6, 2),
                    input_tokens=response["prompt_eval_count"], output_tokens=response["eval_count"],
                    finish=response.get("done_reason"))
        obj = json.loads(response["message"]["content"])
        if meta["finish"] != "stop" or set(obj) != {"target"} or obj["target"] not in SIDES:
            raise ValueError("invalid or truncated action")
        meta["proposal"] = obj["target"]
    except (OSError, KeyError, TypeError, ValueError) as exc:
        meta.update(proposal="invalid", error=type(exc).__name__)
    meta["wall_s"] = round(time.perf_counter() - t, 4)
    return meta


def detect(im, color):
    """Independent pixel check. Reject cropped, multiple or malformed markers."""
    import numpy as np
    r, g, b = np.asarray(im).transpose(2, 0, 1)
    mask = ((r > 190) & (g < 90) & (b < 90) if color == "red"
            else (b > 190) & (g < 130) & (r < 70))
    rows, cols = np.nonzero(mask)
    if not len(rows):
        return {}
    if not (2600 <= len(rows) <= 3025 and np.ptp(rows) == np.ptp(cols) == 54):
        return {}
    u, v = int(cols.min()) + 27, int(rows.min()) + 27
    if abs(u - CENTER) < 28:
        return {}
    return {"left" if u < CENTER else "right": ((BASELINE-v)/1000, (u-CENTER)/1000)}
