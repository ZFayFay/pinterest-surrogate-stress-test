"""Builds README.md and post.md from results.json, so no number is typed by hand."""
import os, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = json.load(open(os.path.join(ROOT, "results.json")))
FP = json.load(open(os.path.join(ROOT, "results", "first_pass", "results.json")))["primary"]
P = R["primary"]["summary"]; H = R["primary"]["hypotheses"]


def pct(x, d=0): return f"{100 * x:.{d}f}%"
def ratio(run, t, m="m1"): return R[run]["summary"][t]["methods"][m]["ratio"]
def rej(run, t, k): return R[run]["summary"][t]["reject_rate"][k]["rate"]
def rel_rmse(t, m): return P[t]["methods"][m]["rmse"] / abs(P[t]["oracle_delta"])


V = dict(
    ctl=pct(P["aa"]["control_prevalence"], 1),
    edge=f'{ratio("primary", "edge_filter"):.2f}', mid=f'{ratio("primary", "midbin_filter"):.2f}',
    dem=f'{ratio("primary", "demotion"):.2f}', rep=f'{ratio("primary", "report_removal"):.2f}',
    edge_over=pct(ratio("primary", "edge_filter") - 1), rep_seen=pct(ratio("primary", "report_removal")),
    rep_missed=pct(1 - ratio("primary", "report_removal")),
    rep_true=pct(-P["report_removal"]["oracle_relative_change"]), edge_true=pct(-P["edge_filter"]["oracle_relative_change"]),
    sign=pct(rej("primary", "aa", "m1_sign_test")), user=pct(rej("primary", "aa", "m2_user_level"), 1),
    sign0=pct(rej("taste0", "aa", "m1_sign_test")), sign025=pct(rej("taste025", "aa", "m1_sign_test")), sign1=pct(rej("taste1", "aa", "m1_sign_test")),
    sign28=pct(rej("days28", "aa", "m1_sign_test")),
    edge1_over=pct(ratio("taste1", "edge_filter") - 1),
    edge0=f'{ratio("taste0", "edge_filter"):.2f}', edge1=f'{ratio("taste1", "edge_filter"):.2f}',
    rep0=f'{ratio("taste0", "report_removal"):.2f}', rep1=f'{ratio("taste1", "report_removal"):.2f}',
    ctl0=pct(R["taste0"]["summary"]["aa"]["control_prevalence"], 1), ctl1=pct(R["taste1"]["summary"]["aa"]["control_prevalence"], 1),
    q10p=pct(ratio("binsq10", "edge_filter")),
    q10=f'{ratio("binsq10", "edge_filter"):.2f}', b100=f'{ratio("bins100", "report_removal"):.2f}',
    e1=pct(rel_rmse("report_removal", "m1")), e3=pct(rel_rmse("report_removal", "m3")),
    e4=pct(rel_rmse("report_removal", "m4_2000")), e5=pct(rel_rmse("report_removal", "m5_2000")),
    e4_500=pct(rel_rmse("report_removal", "m4_500")), e5_10k=pct(rel_rmse("report_removal", "m5_10000")),
    f13=f'{P["report_removal"]["methods"]["m1"]["rmse"] / P["report_removal"]["methods"]["m3"]["rmse"]:.1f}',
    f54=f'{P["report_removal"]["methods"]["m5_2000"]["rmse"] / P["report_removal"]["methods"]["m4_2000"]["rmse"]:.1f}',
    pos=f'{P["report_removal"]["m4_positive_labels"]["2000"]:.0f}',
    fp3=pct(FP["summary"]["aa"]["reject_rate"]["m3_alarm"]["rate"]), fp4=pct(FP["summary"]["aa"]["reject_rate"]["m4_2000"]["rate"]),
    a3=pct(rej("primary", "aa", "m3_alarm_user"), 1), a4=pct(rej("primary", "aa", "m4_2000_user"), 1),
    a3rep=pct(rej("primary", "report_removal", "m3_alarm_user")), a3edge=pct(rej("primary", "edge_filter", "m3_alarm_user")),
    npass=sum(v["pass"] for v in H.values()), nh=len(H),
)
import pandas as pd
_w = pd.read_parquet(os.path.join(ROOT, "data", "world.parquet"), columns=["score"])
V["q90"] = f'{_w.score.quantile(0.9):.2f}'
import glob, numpy as np
_p = pd.concat([pd.read_parquet(f) for f in glob.glob(os.path.join(ROOT, "results", "runs", "primary_*.parquet"))])
_a = _p[_p.treatment == "aa"]
V["fa_rel"] = pct((_a.m1.abs() / _a.oracle_ctl)[_a.m1_p < 0.05].median(), 1)
from scipy import stats as _st
_se_user = _a.m4_2000.abs() / _st.norm.isf(_a.m4_2000_p_user / 2)          # standard error behind the user-level p-value
V["m4_wide"] = pct(np.sqrt((_se_user ** 2).mean()) / _a.m4_2000.std() - 1)
_rr = [ratio(k, "report_removal") for k in ("primary", "prev003", "prev035", "bins100", "taste0", "taste025", "taste1", "days28", "cal50k", "majority")]
V["rep_lo"], V["rep_hi"] = f"{min(_rr):.2f}", f"{max(_rr):.2f}"
V["rep_lo_p"], V["rep_hi_p"] = pct(min(_rr)), pct(max(_rr))
SM = R["small"]["summary"]
small_rows = []
for t in ("report_removal:0.07", "report_removal:0.03", "demotion:0.035", "demotion:0.014"):
    s = SM[t]
    small_rows.append(f'| {t.split(":")[0].replace("_", " ")} | {pct(-s["oracle_relative_change"], 1)} | {s["methods"]["m1"]["ratio"]:.2f} | '
                      f'{pct(s["reject_rate"]["m1_sign_test"]["rate"])} | {pct(s["reject_rate"]["m2_user_level"]["rate"])} | {pct(s["reject_rate"]["m4_2000_user"]["rate"])} |')
V["small_table"] = "\n".join(small_rows)
V["small_aa"] = f'{pct(SM["aa"]["reject_rate"]["m1_sign_test"]["rate"])} / {pct(SM["aa"]["reject_rate"]["m2_user_level"]["rate"])} / {pct(SM["aa"]["reject_rate"]["m4_2000_user"]["rate"])}'

NAMES = {"primary": "Primary", "prev003": "Lower prevalence", "prev035": "Higher prevalence", "bins100": "100 equal-width bins",
         "binsq10": "10 quantile bins", "taste0": "Taste spread 0", "taste025": "Taste spread 0.25", "taste1": "Taste spread 1.0",
         "days28": "28 days", "cal50k": "50,000 calibration labels", "majority": "Majority-vote labels"}
rows = []
for k, name in NAMES.items():
    s = R[k]["summary"]
    rows.append(f'| {name} | {s["aa"]["replications"]} | {pct(s["aa"]["control_prevalence"], 1)} | {ratio(k, "edge_filter"):.2f} | {ratio(k, "midbin_filter"):.2f} | '
                f'{ratio(k, "report_removal"):.2f} | {pct(rej(k, "aa", "m1_sign_test"))} | {pct(rej(k, "aa", "m2_user_level"))} | '
                f'{pct(rej(k, "aa", "m3_alarm_user"))} | {pct(rej(k, "report_removal", "m3_alarm_user"))} |')
V["robust_table"] = "\n".join(rows)


def hrow(k, text, val):
    return f'| {k} | {text} | {val} | {"Pass" if H[k]["pass"] else "**Fail**"} |'


def ci(k): return f'{H[k]["value"]:.2f} [{H[k]["ci"][0]:.2f}, {H[k]["ci"][1]:.2f}]'
V["h_table"] = "\n".join([
    hrow("H1", "Filter on a bin edge: surrogate within 10% of truth", ci("H1")),
    hrow("H2a", "Filter inside a bin: surrogate below 0.90 of truth", ci("H2a")),
    hrow("H2b", "Report removal: surrogate below 0.50 of truth", ci("H2b")),
    hrow("H3a", "A/A: day-level sign test alarms above 10%", f'{pct(H["H3a"]["value"])} [{pct(H["H3a"]["ci"][0])}, {pct(H["H3a"]["ci"][1])}]'),
    hrow("H3b", "A/A: user-level test between 3% and 7.5%", pct(H["H3b"]["value"], 1)),
    hrow("H4", "Label reuse flags report removal (>= 50%) with A/A alarms <= 7.5%", f'{pct(H["H4"]["power_report_removal"])} power, {pct(H["H4"]["false_alarm_aa"])} A/A'),
    hrow("H5", "Targeted labels: half the error of the surrogate and of random labels, A/A alarms <= 7.5%",
         f'error {pct(H["H5"]["rmse_m4"] / H["H5"]["rmse_m1"])} of surrogate, {pct(H["H5"]["rmse_m4"] / H["H5"]["rmse_m5"])} of random; {pct(H["H5"]["aa_false_alarm_m4"])} A/A'),
])
mrows = []
for k, name, n in (("m1", "Surrogate as published", "0"), ("m3", "Reuse existing calibration labels", "0"), ("m4_500", "Targeted labels", "500"),
                   ("m4_2000", "Targeted labels", "2,000"), ("m4_10000", "Targeted labels", "10,000"), ("m5_500", "Random labels + PPI", "500"),
                   ("m5_2000", "Random labels + PPI", "2,000"), ("m5_10000", "Random labels + PPI", "10,000")):
    mrows.append(f'| {name} | {n} | ' + " | ".join(pct(rel_rmse(t, k)) for t in ("edge_filter", "midbin_filter", "demotion", "report_removal")) + " |")
V["m_table"] = "\n".join(mrows)
D = R["decision_table"]
V["d_table"] = "\n".join(f'| {k} | {v["m1_sign_test"]:.0f} | {v["m2_user_level"]:.0f} |' for k, v in D["false_alarms_per_year"].items())
V["d_n0"] = f'{D["no_change_experiments"]:.0f}'

for name in ("README", "post"):
    t = open(os.path.join(ROOT, "templates", f"{name}.md")).read()
    for k, v in V.items():
        t = t.replace("{{" + k + "}}", str(v))
    assert "{{" not in t, t[t.index("{{"):][:60]
    open(os.path.join(ROOT, f"{name}.md"), "w").write(t)
print("written", {k: V[k] for k in ("edge", "mid", "rep", "sign", "user", "e1", "e3", "e4", "e5", "f13", "f54", "a3", "a4", "npass")})
