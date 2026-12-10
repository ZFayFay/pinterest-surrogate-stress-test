# Stress-testing Pinterest's surrogate prevalence metric on public data

An outside test of the method in Xu, O'Sullivan, Paek and Dobi, [Calibrate Globally, Measure Everywhere](https://arxiv.org/abs/2602.16111) (Pinterest, 2026): estimate the prevalence of harmful content in any A/B test arm from ten score bins and one global label sample, with no new labels per experiment.

**Question.** When does that estimate get the treatment-minus-control difference wrong, does its day-level significance test keep its false-alarm rate, and what is the cheapest set of labels that closes the gap?

No Pinterest data is used. The comments and annotations are real and public; users, impressions and treatments are simulated. Nothing here says anything about Pinterest's real experiments or decisions.

**Answer on this data.** 3 of 7 pre-registered predictions passed.

- It tracks score-driven changes: the surrogate's reduction is 1.06x the truth for a filter, 1.05x for demotion.
- It sees 57% of a reduction that does not work through the score (removal of reported items).
- With no real change, the day-level sign test alarms in 75% of experiments (nominal 5%). A user-level test alarms in 5.5%. This depends on how persistent simulated users are: 1% with no persistence.
- 2,000 random labels with prediction-powered inference are worse than no labels. Reusing the calibration labels (zero new labels) cuts the error 4.5x. 2,000 targeted labels are 5.4x better than 2,000 random ones.

| | |
|---|---|
| ![](figures/fig1_ratio.png) | ![](figures/fig2_false_alarms.png) |

## Real and simulated

| Real | Built or simulated here |
|---|---|
| 1.8M public comments and their human annotations (Civil Comments, CC0) | The score model (TF-IDF + logistic regression, trained on 300,000 comments kept out of the experiments) |
| The relation between score and annotator votes | Users, impressions, days, every treatment |
| | The "judge": one random annotator vote per item |

Text stands in for images, annotators for the LLM judge.

## What the authors got right

- Calibration error mostly cancels in a difference. The surrogate was within about 6% on every score-driven treatment, including a filter threshold inside a bin, which I predicted would break it.
- Equal-width bins matter. They keep the high-score tail in separate bins.
- The paper's own filter experiment shows the surrogate's reduction larger than the labeled one (-1.03 against -0.70 points, numbers marked illustrative), the same direction as the overstatement found here.
- The paper states the key assumption itself (the score-to-prevalence mapping holds across arms) and separates levels from deltas.

## Pre-registered hypotheses

Rules were committed before any experiment code ([prereg.md](prereg.md), first commit). Primary run: 400 simulated experiments per treatment, control prevalence 3.9% of impressions.

| | Prediction | Result [95% interval] | Verdict |
|---|---|---|---|
| H1 | Filter on a bin edge: surrogate within 10% of truth | 1.06 [1.06, 1.07] | Pass |
| H2a | Filter inside a bin: surrogate below 0.90 of truth | 1.05 [1.05, 1.06] | **Fail** |
| H2b | Report removal: surrogate below 0.50 of truth | 0.57 [0.57, 0.58] | **Fail** |
| H3a | A/A: day-level sign test alarms above 10% | 75% [71%, 79%] | Pass |
| H3b | A/A: user-level test between 3% and 7.5% | 5.5% | Pass |
| H4 | Label reuse flags report removal (>= 50%) with A/A alarms <= 7.5% | 100% power, 14% A/A | **Fail** |
| H5 | Targeted labels: half the error of the surrogate and of random labels, A/A alarms <= 7.5% | error 23% of surrogate, 18% of random; 12% A/A | **Fail** |

H2b failed on my own threshold: I predicted below 0.50 and got 0.57. The report-removal ratio depends on settings I chose (range 0.34 to 0.66 across the robustness rows below); the direction is the result. H4 and H5 failed on false alarms. Cause and correction are in Addendum 2 of the pre-registration: my standard errors left out the user-level variance of the label correction. With it, A/A alarm rates are 5.2% (label reuse) and 3.5% (targeted, 2,000 labels). That correction was made after seeing results, so the verdicts above stay as they are. For the targeted method the corrected standard error is conservative, about 38% wider than the spread of the estimate across A/A runs, because the sampling weights depend on the experiment's own impressions. Its false-alarm rate is therefore safe, and its power in the small-effects table is understated. For label reuse the corrected standard error matches the spread. The first run is kept in `results/first_pass/`.

## Error on the difference, by method

Typical error (RMSE) as a share of the true change. Lower is better.

| Method | New labels | Edge filter | Mid-bin filter | Demotion | Report removal |
|---|---|---|---|---|---|
| Surrogate as published | 0 | 9% | 8% | 7% | 43% |
| Reuse existing calibration labels | 0 | 7% | 7% | 5% | 10% |
| Targeted labels | 500 | 13% | 15% | 11% | 18% |
| Targeted labels | 2,000 | 8% | 9% | 7% | 10% |
| Targeted labels | 10,000 | 6% | 6% | 4% | 6% |
| Random labels + PPI | 500 | 100% | 110% | 61% | 102% |
| Random labels + PPI | 2,000 | 47% | 54% | 34% | 54% |
| Random labels + PPI | 10,000 | 24% | 24% | 15% | 25% |

- **Reuse existing labels:** surrogate delta + the calibration sample's residuals, weighted by each item's exposure difference between arms. As an alarm (is the gap non-zero?) it fires in 100% of report-removal experiments, 27% of edge-filter experiments and 5.2% of A/A experiments.
- **Targeted labels:** sample items with probability proportional to |exposure difference| x sqrt(f(1-f)). One label serves both arms. With 2,000 labels about 344 come back positive.
- **Random labels + PPI:** the same budget split across arms, sampled by impressions, combined by prediction-powered inference.

![](figures/fig3_rmse.png)

## Robustness

Run whatever the results were. 200 simulated experiments each. Ratio = surrogate reduction / true reduction.

| Setting | Runs | Control prevalence | Edge filter ratio | Mid-bin ratio | Report removal ratio | A/A: sign test | A/A: user-level | A/A: reuse alarm | Report removal: reuse alarm |
|---|---|---|---|---|---|---|---|---|---|
| Primary | 400 | 3.9% | 1.06 | 1.05 | 0.57 | 75% | 6% | 5% | 100% |
| Lower prevalence | 200 | 1.1% | 1.04 | 0.99 | 0.34 | 72% | 4% | 4% | 100% |
| Higher prevalence | 200 | 6.3% | 1.07 | 1.06 | 0.57 | 78% | 4% | 4% | 100% |
| 100 equal-width bins | 200 | 3.9% | 1.05 | 1.05 | 0.58 | 76% | 5% | 6% | 100% |
| 10 quantile bins | 200 | 3.9% | 0.24 | 0.23 | 0.20 | 76% | 4% | 4% | 100% |
| Taste spread 0 | 200 | 1.4% | 1.00 | 0.98 | 0.34 | 1% | 4% | 4% | 99% |
| Taste spread 0.25 | 200 | 1.9% | 1.01 | 0.99 | 0.42 | 44% | 4% | 4% | 100% |
| Taste spread 1.0 | 200 | 11.1% | 1.25 | 1.23 | 0.66 | 88% | 4% | 7% | 96% |
| 28 days | 200 | 3.9% | 1.07 | 1.06 | 0.58 | 85% | 6% | 6% | 100% |
| 50,000 calibration labels | 200 | 3.9% | 1.06 | 1.05 | 0.57 | 79% | 4% | 6% | 100% |
| Majority-vote labels | 200 | 4.0% | 1.05 | 1.04 | 0.60 | 77% | 5% | 6% | 100% |

What moves the conclusions:

- **User persistence** (taste spread) drives the sign-test result. It is my assumption, and it also changes prevalence, so those rows differ in more than one way. With no persistence the sign test is fine.
- **Quantile bins** (10 deciles of item score) put the whole high-score tail in one bin, and the surrogate then sees 0.24 of a filter's effect. The paper lists quantile buckets and finer tail buckets as separate future work; this result is about plain deciles only.
- The surrogate overstates filter reductions by about 6% when users are persistent, and not when they are not (1.00). At taste spread 1.0 the overstatement reaches 1.25, so H1 would fail there. Users who lose filtered content get replacements that are worse than their bin average.

## Small effects (exploratory)

Share of experiments where each test is significant. A/A rates in this run: 76% / 5% / 4% (sign / user-level / targeted).

| Treatment | True relative reduction | Surrogate ratio | Sign test | User-level test | Targeted, 2,000 labels |
|---|---|---|---|---|---|
| report removal | 3.3% | 0.56 | 84% | 8% | 4% |
| report removal | 2.1% | 0.62 | 80% | 8% | 4% |
| demotion | 4.6% | 1.02 | 94% | 44% | 16% |
| demotion | 2.5% | 0.96 | 83% | 12% | 4% |

The sign test's high detection rate comes with its A/A alarm rate, so it is not evidence of sensitivity.

## A per-year illustration

Assumptions, mine: 400 prevalence-relevant experiments a year (from the Pinterest post), half of them with no real change (200). False alarms per year among those:

| User persistence | Sign test over days | User-level test |
|---|---|---|
| no persistence (taste spread 0) | 2 | 9 |
| taste spread 0.25 | 89 | 9 |
| taste spread 0.5 (primary) | 150 | 11 |
| taste spread 1.0 | 175 | 9 |

## What I cannot know from outside

- How persistent real users' exposure is. One labeled A/A study would answer it.
- Scale alone does not settle the sign-test question: with more users per arm, the persistent gap between arms and the daily noise both shrink at the same rate. What matters is how much a user's exposure varies day to day compared with how much users differ from each other.
- How often real treatments act outside the score (reports, hashes, new classifiers, policy rules).
- Real prevalence, real judge error, images instead of text.
- Whether label reuse and targeted labels survive a long-tail catalog. Both need per-item exposure differences. Here a fixed pool of 300,000 items gets about 9 impressions per item per arm; with billions of items and daily churn they would be much noisier.
- Every simulated user is active every day with a fixed taste. Real churn and drift would lower the sign-test alarm rate by an amount I cannot estimate.

A result that would have made me say the method is fine as published: report-removal ratio near 1 and sign-test alarms near 5% at every persistence level. The first did not happen. The second happened only with no persistence.

## Run it

```
pip install numpy pandas scipy scikit-learn pyarrow pyyaml duckdb matplotlib pytest
python run_all.py            # downloads Civil Comments, builds the item tables, runs everything, writes results.json
python src/make_figures.py && python src/build_writeup.py
python -m pytest -q tests    # 6 tests, no download needed
python pipeline/run_demo.py  # the calibration job, the metric and the user-level test as SQL (DuckDB)
```

The full run is about 2,600 replications (each with a control arm and four or five treatment arms) and takes a few hours on two cores. Seeds are fixed; a rerun reproduces `results.json`.

| Path | What |
|---|---|
| `prereg.md`, `config.yaml` | Hypotheses, rules, fixed settings, dated addenda |
| `src/prep.py` | Score model and item table |
| `src/sim.py` | Simulator and the five methods |
| `src/analyze.py` | `results.json` |
| `pipeline/*.sql` | Calibration job, daily metric, user-level test |
| `results/first_pass/` | The first run, before the variance correction |

## Credit

Method: Zehao Xu, Kevin O'Sullivan, Tony Paek, Attila Dobi (Pinterest). Data: Civil Comments (Jigsaw / Conversation AI). Prediction-powered inference: Angelopoulos, Bates, Fannjiang, Jordan, Zrnic (Science, 2023). Hansen-Hurwitz estimator: Hansen and Hurwitz (1943).

Faycal Zouine
