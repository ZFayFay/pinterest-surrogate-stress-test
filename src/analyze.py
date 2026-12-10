"""Turn replication files into results.json. Every number in the write-up is read from that file."""
import os, sys, glob, json, yaml, numpy as np, pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = yaml.safe_load(open(os.path.join(ROOT, "config.yaml")))
A = CFG["alpha"]


def load(name):
    fs = sorted(glob.glob(os.path.join(ROOT, "results", "runs", f"{name}_*.parquet")))
    return pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True) if fs else None


def boot(fn, d, rng, B=2000):
    n = len(d); idx = rng.integers(0, n, (B, n))
    v = np.array([fn(d.iloc[i]) for i in idx])
    return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]


def rate_ci(x, rng):
    x = np.asarray(x, float); n = len(x)
    v = x[rng.integers(0, n, (2000, n))].mean(1)
    return float(x.mean()), [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]


def summarise(df, rng, budgets):
    out = {}
    for t, d in df.groupby("treatment"):
        d = d.reset_index(drop=True)
        r = {"replications": int(len(d)), "control_prevalence": float(d.oracle_ctl.mean()),
             "oracle_delta": float(d.oracle.mean()),
             "oracle_relative_change": float(d.oracle.mean() / d.oracle_ctl.mean())}
        methods = {"m1": "m1", "m3": "m3"} | {f"m4_{n}": f"m4_{n}" for n in budgets} | {f"m5_{n}": f"m5_{n}" for n in budgets}
        r["methods"] = {}
        for k, col in methods.items():
            err = d[col] - d.oracle
            m = {"mean_delta": float(d[col].mean()), "bias": float(err.mean()), "rmse": float(np.sqrt((err ** 2).mean()))}
            if t != "aa":
                m["ratio"] = float(d[col].mean() / d.oracle.mean())
                m["ratio_ci"] = boot(lambda s: s[col].mean() / s.oracle.mean(), d[[col, "oracle"]], rng)
            r["methods"][k] = m
        tests = {"m1_sign_test": "m1_p", "m2_user_level": "m2_p"} | {f"m4_{n}": f"m4_{n}_p" for n in budgets} | {f"m5_{n}": f"m5_{n}_p" for n in budgets}
        # addendum 2 (post hoc): user-level variance, and the conservative version
        tests |= {"m3_alarm_user": "m3_p_user", "m3_alarm_cons": "m3_p_cons"}
        tests |= {f"m4_{n}_user": f"m4_{n}_p_user" for n in budgets} | {f"m4_{n}_cons": f"m4_{n}_p_cons" for n in budgets}
        r["reject_rate"] = {}
        for k, col in tests.items():
            p, ci = rate_ci(d[col] < A, rng); r["reject_rate"][k] = {"rate": p, "ci": ci}
        p, ci = rate_ci(d.m3_alarm, rng); r["reject_rate"]["m3_alarm"] = {"rate": p, "ci": ci}
        r["m1_bias_ci"] = boot(lambda z: (z.m1 - z.oracle).mean(), d[["m1", "oracle"]], rng)
        r["m2_se_mean"] = float(d.m2_se.mean()); r["oracle_delta_sd"] = float(d.oracle.std())
        r["m4_positive_labels"] = {str(n): float(d[f"m4_{n}_pos"].mean()) for n in budgets}
        out[t] = r
    return out


def hypotheses(s):
    e, m, rp, aa = s["edge_filter"], s["midbin_filter"], s["report_removal"], s["aa"]
    H = {}
    ci = e["methods"]["m1"]["ratio_ci"]
    H["H1"] = {"value": e["methods"]["m1"]["ratio"], "ci": ci, "rule": "interval inside [0.90, 1.10]", "pass": bool(ci[0] >= 0.90 and ci[1] <= 1.10)}
    ci = m["methods"]["m1"]["ratio_ci"]
    H["H2a"] = {"value": m["methods"]["m1"]["ratio"], "ci": ci, "rule": "upper end below 0.90", "pass": bool(ci[1] < 0.90)}
    ci = rp["methods"]["m1"]["ratio_ci"]
    H["H2b"] = {"value": rp["methods"]["m1"]["ratio"], "ci": ci, "rule": "upper end below 0.50", "pass": bool(ci[1] < 0.50)}
    x = aa["reject_rate"]["m1_sign_test"]
    H["H3a"] = {"value": x["rate"], "ci": x["ci"], "rule": "lower end above 0.10", "pass": bool(x["ci"][0] > 0.10)}
    x = aa["reject_rate"]["m2_user_level"]
    H["H3b"] = {"value": x["rate"], "ci": x["ci"], "rule": "rate between 0.03 and 0.075", "pass": bool(0.03 <= x["rate"] <= 0.075)}
    pw, fa = rp["reject_rate"]["m3_alarm"]["rate"], aa["reject_rate"]["m3_alarm"]["rate"]
    H["H4"] = {"power_report_removal": pw, "false_alarm_aa": fa, "rule": "power >= 0.50 and A/A alarms <= 0.075", "pass": bool(pw >= 0.5 and fa <= 0.075)}
    r1, r4, r5 = (rp["methods"][k]["rmse"] for k in ("m1", "m4_2000", "m5_2000"))
    fa4 = aa["reject_rate"]["m4_2000"]["rate"]
    H["H5"] = {"rmse_m1": r1, "rmse_m4": r4, "rmse_m5": r5, "aa_false_alarm_m4": fa4,
               "a": bool(r4 <= 0.5 * r1), "b": bool(r4 <= 0.5 * r5), "c": bool(fa4 <= 0.075),
               "rule": "a, b and c", "pass": bool(r4 <= 0.5 * r1 and r4 <= 0.5 * r5 and fa4 <= 0.075)}
    return H


def decision_table(res):
    """Per-year counts under labeled assumptions (config.yaml: decision). Rates come from the runs."""
    D = CFG["decision"]; n0 = D["experiments_per_year"] * D["share_with_no_real_change"]
    out = {"assumptions": D, "no_change_experiments": n0, "false_alarms_per_year": {}}
    for name, label in (("taste0", "no persistence (taste spread 0)"), ("taste025", "taste spread 0.25"),
                        ("primary", "taste spread 0.5 (primary)"), ("taste1", "taste spread 1.0")):
        if name in res:
            rr = res[name]["summary"]["aa"]["reject_rate"]
            out["false_alarms_per_year"][label] = {k: round(n0 * rr[k]["rate"], 1) for k in ("m1_sign_test", "m2_user_level", "m4_2000_user")}
    return out


def main():
    rng = np.random.default_rng(CFG["seed"])
    budgets = CFG["labels"]["new_label_budgets"]
    res = {}
    names = sorted({os.path.basename(f).rsplit("_", 1)[0] for f in glob.glob(os.path.join(ROOT, "results", "runs", "*.parquet"))})
    for name in names:
        s = summarise(load(name), rng, budgets)
        res[name] = {"summary": s}
        if "edge_filter" in s:
            res[name]["hypotheses"] = hypotheses(s)
    fp = os.path.join(ROOT, "results", "first_pass", "results.json")
    if os.path.exists(fp):
        res["first_pass_verdicts"] = {k: v["pass"] for k, v in json.load(open(fp))["primary"]["hypotheses"].items()}
    res["decision_table"] = decision_table(res)
    json.dump(res, open(os.path.join(ROOT, "results.json"), "w"), indent=1)
    for name in names:
        print("==", name, res[name]["summary"]["aa"]["replications"])
        for k, v in res[name].get("hypotheses", {}).items():
            print(k, "PASS" if v["pass"] else "FAIL", {a: (round(b, 4) if isinstance(b, float) else [round(c, 4) for c in b] if isinstance(b, list) else b) for a, b in v.items() if a not in ("rule", "pass")})


if __name__ == "__main__":
    main()
