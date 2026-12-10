"""Reproduces every run with two workers, then writes results.json.   python run_all.py"""
import os, sys, json, subprocess
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.abspath(__file__))
R = ["aa", "edge_filter", "midbin_filter", "report_removal"]
ROBUST = {
    "taste0": ("world", {"taste_sigma": 0}), "taste025": ("world", {"taste_sigma": 0.25}), "taste1": ("world", {"taste_sigma": 1.0}),
    "prev003": ("world_p003", {}), "prev035": ("world_p035", {}),
    "bins100": ("world", {"bins": "eq100"}), "binsq10": ("world", {"bins": "q10"}),
    "cal50k": ("world", {"calibration_labels": 50000}), "majority": ("world", {"majority": True}), "days28": ("world", {"days": 28}),
}
SMALL = ["aa", "report_removal:0.07", "report_removal:0.03", "demotion:0.035", "demotion:0.014"]


def jobs():
    out = [("primary", n, s, "world", {}) for s, n in ((0, 70), (70, 70), (140, 130), (270, 130))]
    for s in (0, 100):
        for name, (world, o) in ROBUST.items():
            if name == "days28":            # twice as long per replication, so half-size chunks
                out += [(name, 50, s + k, world, {"treats": R, **o}) for k in (0, 50)]
            else:
                out.append((name, 100, s, world, {"treats": R, **o}))
        out.append(("small", 100, s, "world", {"treats": SMALL}))
    return out


def run(job):
    name, n, s, world, o = job
    if os.path.exists(os.path.join(ROOT, "results", "runs", f"{name}_{s:04d}.parquet")):
        return
    subprocess.run([sys.executable, os.path.join(ROOT, "src", "sim.py"), name, str(n), str(s), world, json.dumps(o)],
                   check=True, stdout=subprocess.DEVNULL)
    print("done", name, s, flush=True)


if __name__ == "__main__":
    for tag, target in (("", "0.015"), ("_p003", "0.003"), ("_p035", "0.035")):
        if not os.path.exists(os.path.join(ROOT, "data", f"world{tag}.parquet")):
            subprocess.run([sys.executable, os.path.join(ROOT, "src", "prep.py"), target, "300000"] + ([tag] if tag else []), check=True)
    todo = [j for j in jobs() if not os.path.exists(os.path.join(ROOT, "results", "runs", f"{j[0]}_{j[2]:04d}.parquet"))]
    if len(sys.argv) > 1:                   # optional: run only the next N jobs (for time-limited shells)
        todo = todo[:int(sys.argv[1])]
    with ThreadPoolExecutor(2) as ex:
        list(ex.map(run, todo))
    subprocess.run([sys.executable, os.path.join(ROOT, "src", "analyze.py")], check=True)
