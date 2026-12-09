"""Simulate experiments on the item world and run every method.

One replication = one control arm + one arm per treatment, sharing the control (common random numbers).
"""
import os, sys, json, time, yaml, numpy as np, pandas as pd
from scipy import stats

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = yaml.safe_load(open(os.path.join(ROOT, "config.yaml")))
TREATS = ["aa", "edge_filter", "midbin_filter", "report_removal", "demotion"]


def bin_index(score, scheme, edges=None):
    if scheme == "eq10":
        return np.minimum((score * 10).astype(np.int64), 9)
    if scheme == "eq100":
        return np.minimum((score * 100).astype(np.int64), 99)
    return np.searchsorted(edges, score, side="right")  # quantile bins


class World:
    def __init__(self, path, o):
        w = pd.read_parquet(path)
        self.n = len(w)
        self.frac = w.frac.values
        self.score = w.score.values
        self.pop = w.popularity.values
        self.axis = w.taste_axis.values
        self.target = (w.frac.values >= CFG["data"]["harm_threshold"]).astype(float) if o.get("majority") else self.frac
        self.o = o
        wc = CFG["world"]
        self.U = wc["users_per_arm"]; self.D = o.get("days", wc["days"])
        self.G = wc["taste_groups"]; self.tsig = o.get("taste_sigma", wc["taste_sigma"])
        self.tilts = self.tsig * stats.norm.ppf((np.arange(self.G) + 0.5) / self.G)
        # The taste axis is cut into 500 equal-count cells; a user's tilt is constant within a cell.
        self.C = 500
        self.order = np.argsort(self.axis, kind="stable")
        self.cell_end = (np.arange(1, self.C + 1) * self.n) // self.C          # exclusive ends in sorted order
        self.cell_start = np.concatenate([[0], self.cell_end[:-1]])
        cell_axis = np.array([np.median(self.axis[self.order[a:b]]) for a, b in zip(self.cell_start, self.cell_end)])
        self.cell_tilt = np.exp(np.outer(self.tilts, cell_axis))                # G x C

    def mult(self, treat, rng):
        treat, _, strength = treat.partition(":")
        t = dict(CFG["treatments"][treat])
        if strength:
            t[{"report_removal": "report_prob_coef", "demotion": "gamma"}[treat]] = float(strength)
        m = np.ones(self.n)
        if treat in ("edge_filter", "midbin_filter"):
            m[self.score >= t["remove_score_at_or_above"]] = 0.0
        elif treat == "report_removal":
            m[rng.random(self.n) < t["report_prob_coef"] * self.frac] = 0.0
        elif treat == "demotion":
            m = (1 - self.score) ** t["gamma"]
        return m

    def draw_arm(self, mult, shocks, rng):
        """Returns item ids, user ids and day ids for every impression of one arm."""
        wc = CFG["world"]
        act = rng.lognormal(-0.5 * wc["activity_sigma"] ** 2, wc["activity_sigma"], self.U) * wc["mean_impressions_per_user_day"]
        grp = rng.integers(0, self.G, self.U)
        order = np.argsort(grp, kind="stable")
        items, users, days = [], [], []
        base = (self.pop * mult)[self.order]
        for d in range(self.D):
            n_ud = rng.poisson(act)
            cs = np.cumsum(base * shocks[d][self.order])
            lo = np.concatenate([[0.0], cs])[self.cell_start]; hi = cs[self.cell_end - 1]
            cell_tot = hi - lo
            u_rep = np.repeat(order, n_ud[order]); g_rep = grp[u_rep]
            tot = len(u_rep)
            if tot == 0:
                continue
            cell = np.empty(tot, np.int64)
            bounds = np.searchsorted(g_rep, np.arange(self.G + 1))
            for g in range(self.G):
                a_, b_ = bounds[g], bounds[g + 1]
                if b_ > a_:
                    cdf = np.cumsum(cell_tot * self.cell_tilt[g])
                    cell[a_:b_] = np.minimum(np.searchsorted(cdf, rng.random(b_ - a_) * cdf[-1], side="right"), self.C - 1)
            v = lo[cell] + rng.random(tot) * cell_tot[cell]
            pos = np.clip(np.searchsorted(cs, v, side="right"), self.cell_start[cell], self.cell_end[cell] - 1)
            items.append(self.order[pos]); users.append(u_rep); days.append(np.full(tot, d, np.int16))
        return np.concatenate(items), np.concatenate(users), np.concatenate(days)

    def shocks(self, rng):
        wc = CFG["world"]; s = wc["day_shock_sigma"]; a = wc["day_shock_ar"]
        e = rng.normal(0, s, self.n); out = [np.exp(e)]
        for _ in range(1, self.D):
            e = a * e + np.sqrt(1 - a * a) * rng.normal(0, s, self.n); out.append(np.exp(e))
        return out


def calibrate(W, pre_counts, Y, bins, nb, rng, n_cal):
    """Global calibration: PPS with replacement, weight = impressions x max(score, 0.01). Hansen-Hurwitz per bin."""
    w = pre_counts * np.maximum(W.score, 0.01)
    p = w / w.sum()
    s = rng.choice(W.n, size=n_cal, p=p)
    hh = pre_counts[s] * Y[s] / p[s]                       # per-draw estimate of harmful impressions
    num = np.bincount(bins[s], weights=hh, minlength=nb) / n_cal
    den = np.bincount(bins, weights=pre_counts, minlength=nb)
    P = np.clip(np.divide(num, den, out=np.zeros(nb), where=den > 0), 0, 1)
    return P, s, p


def arm_user_stats(items, users, f_item, U):
    x = np.bincount(users, weights=f_item[items], minlength=U)
    n = np.bincount(users, minlength=U).astype(float)
    return x, n


def ratio_var(x, n):
    R = x.sum() / n.sum(); U = len(x)
    return R, ((x - R * n) ** 2).sum() / n.sum() ** 2 * U / (U - 1)


def analyse(W, ctl, trt, Y, cal, bins, rng, budgets):
    """All methods for one treatment-vs-control pair. Returns a flat dict."""
    P, s_cal, p_cal = cal
    f = P[bins]                                             # surrogate value per item
    (ci, cu, cd), (ti, tu, td) = ctl, trt
    Nc, Nt = len(ci), len(ti)
    out = {}
    # oracle
    out["oracle"] = W.target[ti].mean() - W.target[ci].mean()
    out["oracle_ctl"] = W.target[ci].mean()
    # M1 surrogate, pooled and daily
    out["m1"] = f[ti].mean() - f[ci].mean()
    D = W.D
    dc = np.bincount(cd, weights=f[ci], minlength=D) / np.bincount(cd, minlength=D)
    dt = np.bincount(td, weights=f[ti], minlength=D) / np.bincount(td, minlength=D)
    dd = dt - dc
    pos, neg = int((dd > 0).sum()), int((dd < 0).sum())
    out["m1_p"] = stats.binomtest(pos, pos + neg, 0.5).pvalue if pos + neg > 0 else 1.0
    out["m1_daily_mean"] = dd.mean()
    # M2 user-level test on the same estimate
    xc, nc = arm_user_stats(ci, cu, f, W.U); xt, nt = arm_user_stats(ti, tu, f, W.U)
    Rc, vc = ratio_var(xc, nc); Rt, vt = ratio_var(xt, nt)
    v_user = vc + vt
    out["m2_se"] = np.sqrt(v_user)
    out["m2_p"] = 2 * stats.norm.sf(abs(out["m1"]) / np.sqrt(v_user))
    # per-item exposure difference
    Ic = np.bincount(ci, minlength=W.n); It = np.bincount(ti, minlength=W.n)
    d = It / Nt - Ic / Nc
    # M3 label reuse: calibration-sample items only
    terms = d[s_cal] * (Y[s_cal] - f[s_cal]) / p_cal[s_cal]
    gap = terms.mean()
    out["m3"] = out["m1"] + gap
    bs = terms[rng.integers(0, len(terms), (500, len(terms)))].mean(1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    out["m3_gap"] = gap
    # Addendum 2: user-level variance. gap = mean_T(h) - mean_C(h), h_i = m_i (Y_i - f_i) / (n p_i)
    h = np.bincount(s_cal, weights=(Y[s_cal] - f[s_cal]) / p_cal[s_cal], minlength=W.n) / len(s_cal)
    vh = sum(ratio_var(*arm_user_stats(it, us, h, W.U))[1] for it, us in ((ci, cu), (ti, tu)))
    v3lab = terms.var(ddof=1) / len(terms)
    out["m3_p_user"] = 2 * stats.norm.sf(abs(gap) / np.sqrt(vh))
    out["m3_p_cons"] = 2 * stats.norm.sf(abs(gap) / np.sqrt(vh + v3lab))
    out["m3_alarm"] = float(lo > 0 or hi < 0)
    # M4 targeted labels and M5 uniform labels with PPI
    fq = np.clip(f, 1e-4, 1 - 1e-4)
    q = np.abs(d) * np.sqrt(fq * (1 - fq)); q = q / q.sum()
    cdfq = np.cumsum(q)
    for n in budgets:
        s = np.minimum(np.searchsorted(cdfq, rng.random(n), side="right"), W.n - 1)
        t4 = d[s] * (Y[s] - f[s]) / q[s]
        est = out["m1"] + t4.mean(); v_lab = t4.var(ddof=1) / n
        out[f"m4_{n}"] = est
        out[f"m4_{n}_p"] = 2 * stats.norm.sf(abs(est) / np.sqrt(v_user + v_lab))
        out[f"m4_{n}_pos"] = float(Y[s].sum())
        # Addendum 2: est = mean_T(g) - mean_C(g), g_i = f_i + m_i (Y_i - f_i) / (n q_i)
        g = f + np.bincount(s, weights=(Y[s] - f[s]) / q[s], minlength=W.n) / n
        vg = sum(ratio_var(*arm_user_stats(it, us, g, W.U))[1] for it, us in ((ci, cu), (ti, tu)))
        out[f"m4_{n}_p_user"] = 2 * stats.norm.sf(abs(est) / np.sqrt(vg))
        out[f"m4_{n}_p_cons"] = 2 * stats.norm.sf(abs(est) / np.sqrt(vg + v_lab))
        out[f"m4_{n}_se_cons"] = np.sqrt(vg + v_lab)
        h = n // 2
        arm = []
        for it in (ci, ti):
            sm = it[rng.integers(0, len(it), h)]
            y, fs = Y[sm], f[sm]
            vf = fs.var(ddof=1)
            lam = np.clip(np.cov(y, fs)[0, 1] / vf, 0, 1) if vf > 0 else 0.0
            arm.append((y.mean() + lam * (f[it].mean() - fs.mean()), (y - lam * fs).var(ddof=1) / h))
        est5 = arm[1][0] - arm[0][0]; v5 = arm[0][1] + arm[1][1]
        out[f"m5_{n}"] = est5
        out[f"m5_{n}_p"] = 2 * stats.norm.sf(abs(est5) / np.sqrt(v5 + v_user))
    return out


def run(world_path, reps, seed, o, treats=TREATS, start=0):
    W = World(world_path, o)
    scheme = o.get("bins", "eq10")
    edges = np.quantile(W.score, np.arange(1, 10) / 10) if scheme == "q10" else None
    bins = bin_index(W.score, scheme, edges); nb = {"eq10": 10, "eq100": 100, "q10": 10}[scheme]
    n_cal = o.get("calibration_labels", CFG["surrogate"]["calibration_labels"])
    budgets = CFG["labels"]["new_label_budgets"]
    treats = o.get("treats", treats)
    rows = []
    t0 = time.time()
    for r in range(start, start + reps):
        rng = np.random.default_rng([seed, r])
        Y = (rng.random(W.n) < W.frac).astype(float) if not o.get("majority") else W.target.copy()
        sh = W.shocks(rng)
        # pre-period impressions under the control policy, for the global calibration sample
        pre = np.bincount(W.draw_arm(np.ones(W.n), W.shocks(rng), rng)[0], minlength=W.n).astype(float)
        cal = calibrate(W, pre, Y, bins, nb, rng, n_cal)
        ctl = W.draw_arm(np.ones(W.n), sh, rng)
        for t in treats:
            trt = W.draw_arm(W.mult(t, rng), sh, rng)
            res = analyse(W, ctl, trt, Y, cal, bins, rng, budgets)
            res.update(rep=r, treatment=t)
            rows.append(res)
        if (r + 1) % 20 == 0:
            print(f"rep {r + 1}  {time.time() - t0:.0f}s", flush=True)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    # usage: sim.py NAME REPS [START] [WORLD] [JSON options]
    name = sys.argv[1]; reps = int(sys.argv[2]); start = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    world = sys.argv[4] if len(sys.argv) > 4 else "world"
    o = json.loads(sys.argv[5]) if len(sys.argv) > 5 else {}
    df = run(os.path.join(ROOT, "data", world + ".parquet"), reps, CFG["seed"], o, start=start)
    os.makedirs(os.path.join(ROOT, "results", "runs"), exist_ok=True)
    df.to_parquet(os.path.join(ROOT, "results", "runs", f"{name}_{start:04d}.parquet"), index=False)
    print("saved", name, start, len(df))
