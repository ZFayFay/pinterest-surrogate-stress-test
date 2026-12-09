"""Build the item world from Civil Comments.

Real: comment text and annotator fractions. Built here: the score model.
Output: data/world.parquet with one row per item (frac, score, harmful flag, popularity, taste axis).
"""
import os, sys, yaml, numpy as np, pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = yaml.safe_load(open(os.path.join(ROOT, "config.yaml")))
URLS = [f"https://huggingface.co/api/datasets/google/civil_comments/parquet/default/train/{i}.parquet" for i in (0, 1)]


def load_raw():
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    parts = []
    for i, u in enumerate(URLS):
        p = os.path.join(ROOT, "data", f"train_{i}.parquet")
        if not os.path.exists(p):
            import urllib.request
            urllib.request.urlretrieve(u, p)
        parts.append(pd.read_parquet(p, columns=["text", "toxicity"]))
    return pd.concat(parts, ignore_index=True)


def main(target=None, pool=None, tag=""):
    rng = np.random.default_rng(CFG["seed"])
    df = load_raw()
    n = len(df)
    perm = rng.permutation(n)
    tr = perm[: CFG["data"]["score_train_rows"]]
    world = perm[CFG["data"]["score_train_rows"]:]
    thr = CFG["data"]["harm_threshold"]

    vec = TfidfVectorizer(min_df=5, max_features=200_000, ngram_range=(1, 2), sublinear_tf=True, dtype=np.float32)
    Xtr = vec.fit_transform(df.text.values[tr])
    ytr = (df.toxicity.values[tr] >= thr).astype(int)
    clf = LogisticRegression(C=4.0, max_iter=300).fit(Xtr, ytr)

    frac = df.toxicity.values[world].astype(np.float64)
    # Addendum 1: thin every item with a non-zero annotator fraction, by one common rate,
    # so that the mean annotator fraction (the estimand's scale) hits the target.
    target = target or CFG["data"]["target_item_prevalence"]
    pos = frac > 0
    nat = frac.mean()
    mpos = frac[pos].mean()
    s_ = target / mpos                       # share of non-zero items needed
    theta = s_ * (~pos).sum() / ((1 - s_) * pos.sum())
    keep = ~pos | (rng.random(len(world)) < theta)
    idx = world[keep]
    if pool:  # optional fixed-size item pool, random subset
        idx = rng.choice(idx, size=min(pool, len(idx)), replace=False)
    score = np.concatenate([clf.predict_proba(vec.transform(df.text.values[idx[i:i + 200_000]]))[:, 1]
                            for i in range(0, len(idx), 200_000)])
    frac = df.toxicity.values[idx].astype(np.float64)
    out = pd.DataFrame({"src_row": idx, "frac": frac, "score": score, "harmful": frac >= thr})
    out["popularity"] = rng.lognormal(0.0, CFG["world"]["popularity_sigma"], len(out))
    # taste axis: users with a positive tilt see more content that is both high-score and high-harm
    mix = np.clip(0.5 * out.score + 0.5 * out.frac, 1e-4, 1 - 1e-4)
    z = np.log(mix / (1 - mix))
    out["taste_axis"] = (z - z.mean()) / z.std()
    out.to_parquet(os.path.join(ROOT, "data", f"world{tag}.parquet"), index=False)
    print("raw rows", n, "natural mean frac", round(nat, 4), "world items", len(out),
          "harmful share", round(out.harmful.mean(), 4), "mean frac", round(out.frac.mean(), 4))
    print(out.score.describe(percentiles=[.01, .1, .5, .9, .99, .999]).round(4).to_string())
    b = np.minimum((out.score * 10).astype(int), 9)
    print(out.groupby(b).agg(items=("frac", "size"), mean_frac=("frac", "mean"), harmful=("harmful", "mean")).round(4).to_string())


if __name__ == "__main__":
    a = sys.argv[1:]
    main(float(a[0]) if a else None, int(a[1]) if len(a) > 1 and a[1] != "0" else None, a[2] if len(a) > 2 else "")
