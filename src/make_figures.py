"""Charts for the README and the post. Every value is read from results.json."""
import os, json, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = json.load(open(os.path.join(ROOT, "results.json")))
INK, MUTE, GRID, A, B = "#1f2933", "#6b7280", "#e5e7eb", "#b42318", "#2563a8"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": MUTE, "axes.labelcolor": INK, "xtick.color": MUTE, "ytick.color": MUTE,
                     "axes.titleweight": "bold", "axes.titlesize": 13, "axes.titlelocation": "left"})


def save(fig, name):
    fig.savefig(os.path.join(ROOT, "figures", name), dpi=200, bbox_inches="tight", facecolor="white"); plt.close(fig)


def fig_ratio():
    s = R["primary"]["summary"]
    rows = [("edge_filter", "Filter at score 0.70\n(on a bin edge)"), ("midbin_filter", "Filter at score 0.75\n(inside a bin)"),
            ("demotion", "Demotion by score"), ("report_removal", "Removal of\nreported items")]
    v = [s[k]["methods"]["m1"]["ratio"] for k, _ in rows]
    fig, ax = plt.subplots(figsize=(7.6, 3.6))
    y = np.arange(len(rows))[::-1]
    ax.barh(y, v, height=0.55, color=[B, B, B, A])
    ax.axvline(1, color=INK, lw=1); ax.text(1.0, len(rows) - 0.42, "truth", ha="center", va="bottom", color=INK, fontsize=10)
    for yi, vi in zip(y, v):
        ax.text(vi + 0.015, yi, f"{vi:.2f}", va="center", color=INK)
    ax.set_yticks(y); ax.set_yticklabels([r[1] for r in rows], color=INK)
    ax.set_xlim(0, 1.25); ax.set_xlabel("Surrogate reduction as a share of the true reduction")
    ax.set_title("The surrogate tracks score-driven changes and sees about half of the other kind")
    ax.xaxis.grid(True, color=GRID); ax.set_axisbelow(True)
    save(fig, "fig1_ratio.png")


def fig_false_alarms():
    pts = [("taste0", 0.0), ("taste025", 0.25), ("primary", 0.5), ("taste1", 1.0)]
    x = [p[1] for p in pts]
    sign = [100 * R[p[0]]["summary"]["aa"]["reject_rate"]["m1_sign_test"]["rate"] for p in pts]
    user = [100 * R[p[0]]["summary"]["aa"]["reject_rate"]["m2_user_level"]["rate"] for p in pts]
    fig, ax = plt.subplots(figsize=(7.6, 3.8))
    ax.plot(x, sign, color=A, lw=2, marker="o", ms=7); ax.plot(x, user, color=B, lw=2, marker="o", ms=7)
    ax.axhline(5, color=MUTE, lw=1, ls=(0, (4, 3))); ax.text(1.0, 6.5, "nominal 5%", ha="right", color=MUTE, fontsize=10)
    ax.text(x[-1], sign[-1] - 6, "Sign test over days", color=A, ha="right", va="top", fontweight="bold")
    ax.text(x[-1], user[-1] + 9, "User-level test", color=B, ha="right", fontweight="bold")
    for xi, si in zip(x, sign):
        ax.text(xi + (0.03 if xi == 0 else 0), si + (9 if xi == 0 else 3), f"{si:.0f}%", ha="center", color=INK, fontsize=10)
    ax.set_ylim(0, 108); ax.set_xticks(x)
    ax.set_xlabel("How strongly each user's content tilts toward or away from harmful items (simulated)")
    ax.set_ylabel("False alarms in A/A tests (%)")
    ax.set_title("No real change: the day-level test alarms more as users persist")
    ax.yaxis.grid(True, color=GRID); ax.set_axisbelow(True)
    save(fig, "fig2_false_alarms.png")


def fig_rmse():
    m = R["primary"]["summary"]["report_removal"]["methods"]
    true = abs(R["primary"]["summary"]["report_removal"]["oracle_delta"])
    rows = [("m1", "Surrogate as published", "0", MUTE), ("m3", "Reuse existing labels", "0", B),
            ("m4_500", "Targeted labels", "500", B), ("m4_2000", "Targeted labels", "2,000", B), ("m4_10000", "Targeted labels", "10,000", B),
            ("m5_500", "Random labels + PPI", "500", A), ("m5_2000", "Random labels + PPI", "2,000", A), ("m5_10000", "Random labels + PPI", "10,000", A)]
    v = [100 * m[k]["rmse"] / true for k, *_ in rows]
    fig, ax = plt.subplots(figsize=(7.6, 4.4))
    y = np.arange(len(rows))[::-1]
    ax.barh(y, v, height=0.6, color=[r[3] for r in rows])
    for yi, vi in zip(y, v):
        ax.text(vi + 1.5, yi, f"{vi:.0f}%", va="center", color=INK)
    ax.set_yticks(y); ax.set_yticklabels([f"{r[1]}  ·  {r[2]} new" for r in rows], color=INK)
    ax.set_xlim(0, max(v) * 1.15); ax.set_xlabel("Typical error on the change, as % of the true change (RMSE)")
    ax.set_title("Removal of reported items: which labels repair the estimate")
    ax.xaxis.grid(True, color=GRID); ax.set_axisbelow(True)
    save(fig, "fig3_rmse.png")


def cover():
    fig = plt.figure(figsize=(16, 9), dpi=100); fig.patch.set_facecolor("#111827")
    ax = fig.add_axes([0, 0, 1, 1]); ax.axis("off"); ax.set_xlim(0, 16); ax.set_ylim(0, 9)
    rng = np.random.default_rng(3); edges = np.linspace(1.2, 14.8, 11); h = [4.6, 2.9, 2.2, 1.7, 1.4, 1.15, 0.95, 0.8, 0.7, 0.62]
    for i in range(10):
        ax.add_patch(plt.Rectangle((edges[i] + 0.08, 1.2), edges[1] - edges[0] - 0.16, h[i], color="#374151"))
        n = int(40 * h[i]); xs = rng.uniform(edges[i] + 0.2, edges[i + 1] - 0.2, n); ys = rng.uniform(1.3, 1.1 + h[i], n)
        bad = rng.random(n) < (0.03 + 0.09 * i)
        ax.scatter(xs[~bad], ys[~bad], s=26, color="#9ca3af", lw=0); ax.scatter(xs[bad], ys[bad], s=42, color="#ef4444", lw=0)
    ax.text(1.2, 7.6, "Ten score bins, one label sample,", color="white", fontsize=44, fontweight="bold")
    ax.text(1.2, 6.5, "thousands of experiments.", color="white", fontsize=44, fontweight="bold")
    ax.text(1.2, 0.55, "low score", color="#9ca3af", fontsize=20); ax.text(14.8, 0.55, "high score", color="#9ca3af", fontsize=20, ha="right")
    fig.savefig(os.path.join(ROOT, "figures", "cover.png"), dpi=100, facecolor=fig.get_facecolor()); plt.close(fig)


if __name__ == "__main__":
    fig_ratio(); fig_false_alarms(); fig_rmse(); cover(); print("figures written")
