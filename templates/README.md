# Stress-testing Pinterest's surrogate prevalence metric on public data

An outside test of the method in Xu, O'Sullivan, Paek and Dobi, [Calibrate Globally, Measure Everywhere](https://arxiv.org/abs/2602.16111) (Pinterest, 2026): estimate the prevalence of harmful content in any A/B test arm from ten score bins and one global label sample, with no new labels per experiment.

**Question.** When does that estimate get the treatment-minus-control difference wrong, does its day-level significance test keep its false-alarm rate, and what is the cheapest set of labels that closes the gap?

No Pinterest data is used. The comments and annotations are real and public; users, impressions and treatments are simulated. Nothing here says anything about Pinterest's real experiments or decisions.

**Answer on this data.** {{npass}} of {{nh}} pre-registered predictions passed.

- It tracks score-driven changes: the surrogate's reduction is {{edge}}x the truth for a filter, {{dem}}x for demotion.
- It sees {{rep_seen}} of a reduction that does not work through the score (removal of reported items).
- With no real change, the day-level sign test alarms in {{sign}} of experiments (nominal 5%). A user-level test alarms in {{user}}. This depends on how persistent simulated users are: {{sign0}} with no persistence.
- 2,000 random labels with prediction-powered inference are worse than no labels. Reusing the calibration labels (zero new labels) cuts the error {{f13}}x. 2,000 targeted labels are {{f54}}x better than 2,000 random ones.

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

Rules were committed before any experiment code ([prereg.md](prereg.md), first commit). Primary run: 400 simulated experiments per treatment, control prevalence {{ctl}} of impressions.

| | Prediction | Result [95% interval] | Verdict |
|---|---|---|---|
{{h_table}}

H2b failed on my own threshold: I predicted below 0.50 and got {{rep}}. The report-removal ratio depends on settings I chose (range {{rep_lo}} to {{rep_hi}} across the robustness rows below); the direction is the result. H4 and H5 failed on false alarms. Cause and correction are in Addendum 2 of the pre-registration: my standard errors left out the user-level variance of the label correction. With it, A/A alarm rates are {{a3}} (label reuse) and {{a4}} (targeted, 2,000 labels). That correction was made after seeing results, so the verdicts above stay as they are. For the targeted method the corrected standard error is conservative, about {{m4_wide}} wider than the spread of the estimate across A/A runs, because the sampling weights depend on the experiment's own impressions. Its false-alarm rate is therefore safe, and its power in the small-effects table is understated. For label reuse the corrected standard error matches the spread. The first run is kept in `results/first_pass/`.

## Error on the difference, by method

Typical error (RMSE) as a share of the true change. Lower is better.

| Method | New labels | Edge filter | Mid-bin filter | Demotion | Report removal |
|---|---|---|---|---|---|
{{m_table}}

- **Reuse existing labels:** surrogate delta + the calibration sample's residuals, weighted by each item's exposure difference between arms. As an alarm (is the gap non-zero?) it fires in {{a3rep}} of report-removal experiments, {{a3edge}} of edge-filter experiments and {{a3}} of A/A experiments.
- **Targeted labels:** sample items with probability proportional to |exposure difference| x sqrt(f(1-f)). One label serves both arms. With 2,000 labels about {{pos}} come back positive.
- **Random labels + PPI:** the same budget split across arms, sampled by impressions, combined by prediction-powered inference.

![](figures/fig3_rmse.png)

## Robustness

Run whatever the results were. 200 simulated experiments each. Ratio = surrogate reduction / true reduction.

| Setting | Runs | Control prevalence | Edge filter ratio | Mid-bin ratio | Report removal ratio | A/A: sign test | A/A: user-level | A/A: reuse alarm | Report removal: reuse alarm |
|---|---|---|---|---|---|---|---|---|---|
{{robust_table}}

What moves the conclusions:

- **User persistence** (taste spread) drives the sign-test result. It is my assumption, and it also changes prevalence, so those rows differ in more than one way. With no persistence the sign test is fine.
- **Quantile bins** (10 deciles of item score) put the whole high-score tail in one bin, and the surrogate then sees {{q10}} of a filter's effect. The paper lists quantile buckets and finer tail buckets as separate future work; this result is about plain deciles only.
- The surrogate overstates filter reductions by about {{edge_over}} when users are persistent, and not when they are not ({{edge0}}). At taste spread 1.0 the overstatement reaches {{edge1}}, so H1 would fail there. Users who lose filtered content get replacements that are worse than their bin average.

## Small effects (exploratory)

Share of experiments where each test is significant. A/A rates in this run: {{small_aa}} (sign / user-level / targeted).

| Treatment | True relative reduction | Surrogate ratio | Sign test | User-level test | Targeted, 2,000 labels |
|---|---|---|---|---|---|
{{small_table}}

The sign test's high detection rate comes with its A/A alarm rate, so it is not evidence of sensitivity.

## A per-year illustration

Assumptions, mine: 400 prevalence-relevant experiments a year (from the Pinterest post), half of them with no real change ({{d_n0}}). False alarms per year among those:

| User persistence | Sign test over days | User-level test |
|---|---|---|
{{d_table}}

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
