"""Rebuild deterministic artifacts from the 21 lines captured live on stdout."""
import hashlib
import json
import platform
import statistics
from pathlib import Path

import mujoco
import numpy as np
import PIL

from run import Study, XML, digest
from vision import MODEL, OPTIONS


class Recovery(Study):
    def __init__(self, out, lines):
        super().__init__(out, [])
        self.lines = lines

    def propose(self, im, color, case, k):
        cid, tick, task, action, latency = self.lines[len(self.calls)].split()
        assert (cid, int(tick), task) == (case, k, color)
        self.archive.append(dict(id=case, tick=k, color=color, proposal=action, wall_s=float(latency),
                                 sha256=digest(im), image_hash_source="deterministic replay"))
        return super().propose(im, color, case, k)


def main():
    import sys
    source, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(exist_ok=False, parents=True)
    study = Recovery(out, source.read_text().strip().splitlines())
    study.collect()
    assert len(study.calls) == len(study.lines)
    (out/"calls.jsonl").write_text("".join(json.dumps(r, separators=(",", ":"))+"\n" for r in study.calls))
    t = [r["wall_s"] for r in study.calls]
    report = dict(source="Live WSL stdout for proposals and HTTP latency. Simulator replay for image hashes and trajectories.",
                  kernel=platform.release(), python=platform.python_version(), numpy=np.__version__,
                  mujoco=mujoco.__version__, pillow=PIL.__version__, model=MODEL, options=OPTIONS,
                  xml_sha256=hashlib.sha256(XML.read_bytes()).hexdigest(), metrics=study.summary(),
                  latency_s=dict(median=statistics.median(t), p95=round(float(np.percentile(t,95)), 4),
                                 max=max(t), sum=round(sum(t),4)))
    (out/"summary.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
