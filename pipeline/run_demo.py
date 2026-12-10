"""Small end-to-end demo: simulate one experiment, load it into DuckDB, run the three SQL jobs.

    python pipeline/run_demo.py [treatment]      # default: report_removal
"""
import os, sys, numpy as np, pandas as pd, duckdb
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import sim


def build(con, W, treat, rng, n_cal=10000):
    """Write items, calibration_draws and impressions tables for one experiment."""
    Y = (rng.random(W.n) < W.frac).astype(float)
    pre = np.bincount(W.draw_arm(np.ones(W.n), W.shocks(rng), rng)[0], minlength=W.n).astype(float)
    w = pre * np.maximum(W.score, 0.01); p = w / w.sum()
    s = rng.choice(W.n, size=n_cal, p=p)
    sh = W.shocks(rng)
    ci, cu, cd = W.draw_arm(np.ones(W.n), sh, rng)
    ti, tu, td = W.draw_arm(W.mult(treat, rng), sh, rng)
    items = pd.DataFrame({"item_id": np.arange(W.n), "score": W.score, "pre_impressions": pre})
    calibration_draws = pd.DataFrame({"item_id": s, "label": Y[s], "p": p[s]})
    impressions = pd.concat([
        pd.DataFrame({"day": cd, "arm": "control", "user_id": cu, "item_id": ci}),
        pd.DataFrame({"day": td, "arm": "treatment", "user_id": tu, "item_id": ti})], ignore_index=True)
    for name, df in (("items", items), ("calibration_draws", calibration_draws), ("impressions", impressions)):
        con.register("_df", df); con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM _df"); con.unregister("_df")
    return dict(Y=Y, pre=pre, p=p, s=s, ctl=(ci, cu, cd), trt=(ti, tu, td))


def run_sql(con):
    for f in ("calibration.sql", "metric.sql", "user_level_test.sql"):
        con.execute(open(os.path.join(ROOT, "pipeline", f)).read())


if __name__ == "__main__":
    treat = sys.argv[1] if len(sys.argv) > 1 else "report_removal"
    W = sim.World(os.path.join(ROOT, "data", "world.parquet"), {})
    con = duckdb.connect()
    build(con, W, treat, np.random.default_rng(1))
    run_sql(con)
    print(con.execute("SELECT * FROM calibration").df().round(4).to_string(index=False))
    print(con.execute("SELECT * FROM metric_daily").df().round(5).to_string(index=False))
    print(con.execute("SELECT * FROM metric_user_level").df().round(5).to_string(index=False))
