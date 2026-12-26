"""Run the three offline experiments and check the CSVs against saved results."""
import argparse
import csv
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import mkdtemp

import numpy as np


ROOT = Path(__file__).resolve().parent
INPUTS = ("calibration.csv", "holdout.csv")
CASES = (
    ("replay.py", "01-delay", ("fit.csv", "errors.csv")),
    ("loop.py", "02-feedback", ("baseline.csv", "corrected.csv",
                                "new_goal_before.csv", "new_goal_after.csv")),
    ("compare.py", "03-command-switch", ("metrics.csv",)),
)


def check_csv(actual, reference, atol=1e-6):
    """Compare labels exactly and numeric fields in the units of the CSV."""
    def read(path):
        with path.open(encoding="utf-8-sig", newline="") as stream:
            header, *rows = csv.reader(stream)
        if not rows or any(len(row) != len(header) for row in rows):
            raise ValueError(f"Missing or incomplete rows in {path.name}")
        values = np.asarray(rows)
        labels = values[:, 0] if header[0] == "variant" else None
        numbers = values[:, 1:] if labels is not None else values
        data = numbers.astype(float)
        if not np.isfinite(data).all():
            raise ValueError(f"Non-finite result in {path.name}")
        return header, labels, data

    header, labels, data = read(actual)
    saved_header, saved_labels, saved = read(reference)
    if header != saved_header or not np.array_equal(labels, saved_labels):
        raise ValueError(f"Column or variant mismatch in {actual.name}")
    np.testing.assert_allclose(data, saved, rtol=0, atol=atol, err_msg=actual.name)
    return f"PASS {actual.name} ({len(data)} rows)"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--regenerate", action="store_true",
                        help="recreate both synthetic inputs in the new run only")
    args = parser.parse_args()
    runs = ROOT / "runs"
    runs.mkdir(exist_ok=True)
    work = Path(mkdtemp(prefix="trial-", dir=runs))
    print("Output directory:", work, flush=True)
    for name in ["arm.xml"] + [case[0] for case in CASES]:
        shutil.copyfile(ROOT / "src" / name, work / name)
    if not args.regenerate:
        for name in INPUTS:
            shutil.copyfile(ROOT / "data" / name, work / name)

    with (work / "run.log").open("w", encoding="utf-8") as log:
        def record(message):
            print(message, flush=True)
            print(message, file=log, flush=True)

        for script, folder, files in CASES:
            cmd = [sys.executable, script]
            if script == "replay.py" and args.regenerate:
                cmd.append("--generate")
            record(f"\n[{folder}] python {' '.join(cmd[1:])}")
            result = subprocess.run(cmd, cwd=work, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True,
                                    env={**os.environ, "MUJOCO_GL": "disable",
                                         "PYTHONIOENCODING": "utf-8"},
                                    encoding="utf-8")
            record(result.stdout.rstrip())
            result.check_returncode()
            if script == "replay.py" and args.regenerate:
                for name in INPUTS:
                    record(check_csv(work / name, ROOT / "data" / name, atol=1e-9))
            for name in files:
                record(check_csv(work / name, ROOT / "results" / folder / name))
        record("\nPASS all three offline experiments")


if __name__ == "__main__":
    main()
