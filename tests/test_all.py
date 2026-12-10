import os, sys, numpy as np, pandas as pd, pytest, duckdb
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src")); sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import sim, run_demo


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    """A small synthetic item table, so tests do not need the download."""
    rng = np.random.default_rng(0); n = 6000
    score = rng.beta(0.4, 6, n)
    frac = np.clip(score * rng.uniform(0.3, 1.5, n), 0, 1) * (rng.random(n) < 0.5)
    mix = np.clip(0.5 * score + 0.5 * frac, 1e-4, 1 - 1e-4); z = np.log(mix / (1 - mix))
    df = pd.DataFrame({"frac": frac, "score": score, "harmful": frac >= 0.5,
                       "popularity": rng.lognormal(0, 1.5, n), "taste_axis": (z - z.mean()) / z.std()})
    p = tmp_path_factory.mktemp("w") / "world.parquet"; df.to_parquet(p)
    sim.CFG["world"]["users_per_arm"] = 400
    return sim.World(str(p), {"days": 6})


def test_filters_remove_what_they_say(world):
    rng = np.random.default_rng(1)
    assert (world.mult("edge_filter", rng)[world.score >= 0.70] == 0).all()
    assert (world.mult("edge_filter", rng)[world.score < 0.70] == 1).all()
    m = world.mult("report_removal", rng)
    assert m[world.frac == 0].min() == 1            # an item nobody finds harmful is never reported
    items = world.draw_arm(world.mult("midbin_filter", rng), world.shocks(rng), rng)[0]
    assert world.score[items].max() < 0.75


def test_calibration_is_unbiased(world):
    """Hansen-Hurwitz bin prevalence, averaged over many samples, matches the full-label answer."""
    rng = np.random.default_rng(2)
    bins = sim.bin_index(world.score, "eq10")
    pre = np.bincount(world.draw_arm(np.ones(world.n), world.shocks(rng), rng)[0], minlength=world.n).astype(float)
    Y = (rng.random(world.n) < world.frac).astype(float)
    truth = np.bincount(bins, pre * Y, 10) / np.maximum(np.bincount(bins, pre, 10), 1)
    est = np.mean([sim.calibrate(world, pre, Y, bins, 10, rng, 4000)[0] for _ in range(200)], axis=0)
    big = np.bincount(bins, pre, 10) > 0.02 * pre.sum()
    assert np.allclose(est[big], truth[big], atol=0.01)


def test_targeted_estimate_is_a_difference_of_arm_means(world):
    """The identity behind the user-level variance in addendum 2."""
    rng = np.random.default_rng(3)
    bins = sim.bin_index(world.score, "eq10")
    Y = (rng.random(world.n) < world.frac).astype(float)
    sh = world.shocks(rng)
    pre = np.bincount(world.draw_arm(np.ones(world.n), sh, rng)[0], minlength=world.n).astype(float)
    P, s_cal, p_cal = sim.calibrate(world, pre, Y, bins, 10, rng, 2000)
    f = P[bins]
    ci = world.draw_arm(np.ones(world.n), sh, rng)[0]; ti = world.draw_arm(world.mult("report_removal", rng), sh, rng)[0]
    d = np.bincount(ti, minlength=world.n) / len(ti) - np.bincount(ci, minlength=world.n) / len(ci)
    q = np.abs(d) + 1e-12; q /= q.sum(); n = 500
    s = rng.choice(world.n, n, p=q)
    est = (f[ti].mean() - f[ci].mean()) + (d[s] * (Y[s] - f[s]) / q[s]).mean()
    g = f + np.bincount(s, weights=(Y[s] - f[s]) / q[s], minlength=world.n) / n
    assert np.isclose(est, g[ti].mean() - g[ci].mean())


def test_ratio_variance_matches_user_bootstrap():
    rng = np.random.default_rng(4); U = 3000
    n = rng.poisson(30, U) + 1.0; x = rng.binomial(n.astype(int), rng.beta(2, 30, U)).astype(float)
    _, v = sim.ratio_var(x, n)
    idx = rng.integers(0, U, (2000, U))
    boot = (x[idx].sum(1) / n[idx].sum(1)).var()
    assert abs(v / boot - 1) < 0.15


def test_same_seed_same_numbers(world, tmp_path):
    p = tmp_path / "w.parquet"
    pd.DataFrame({"frac": world.frac, "score": world.score, "harmful": world.frac >= .5,
                  "popularity": world.pop, "taste_axis": world.axis}).to_parquet(p)
    a = sim.run(str(p), 2, 7, {"days": 4, "treats": ["aa", "report_removal"]})
    b = sim.run(str(p), 2, 7, {"days": 4, "treats": ["aa", "report_removal"]})
    pd.testing.assert_frame_equal(a, b)


def test_sql_metric_matches_python(world):
    con = duckdb.connect(); rng = np.random.default_rng(5)
    t = run_demo.build(con, world, "report_removal", rng, n_cal=3000)
    run_demo.run_sql(con)
    bins = sim.bin_index(world.score, "eq10")
    num = np.bincount(bins[t["s"]], t["pre"][t["s"]] * t["Y"][t["s"]] / t["p"][t["s"]], 10) / 3000
    den = np.bincount(bins, t["pre"], 10)
    P = np.clip(np.divide(num, den, out=np.zeros(10), where=den > 0), 0, 1)
    cal = con.execute("SELECT bin, prevalence FROM calibration ORDER BY bin").df()
    assert np.allclose(cal.prevalence.values, P[cal.bin.values])
    f = P[bins]; (ci, cu, cd), (ti, tu, td) = t["ctl"], t["trt"]
    daily = con.execute("SELECT delta FROM metric_daily ORDER BY day").df().delta.values
    py = np.array([f[ti[td == d]].mean() - f[ci[cd == d]].mean() for d in range(world.D)])
    assert np.allclose(daily, py)
    delta, se, z = con.execute("SELECT * FROM metric_user_level").fetchone()
    Rc, vc = sim.ratio_var(*sim.arm_user_stats(ci, cu, f, world.U)); Rt, vt = sim.ratio_var(*sim.arm_user_stats(ti, tu, f, world.U))
    # users with zero impressions are absent from the SQL table; compare with those users dropped
    def rv(items, users):
        x, n = sim.arm_user_stats(items, users, f, world.U); k = n > 0
        return sim.ratio_var(x[k], n[k])
    (Rc, vc), (Rt, vt) = rv(ci, cu), rv(ti, tu)
    assert np.isclose(delta, Rt - Rc) and np.isclose(se, np.sqrt(vc + vt))
