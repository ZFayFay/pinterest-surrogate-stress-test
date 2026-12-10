# Pre-registration

Written and committed before any experiment code was run. Date: 2026-12-09.

## What this is

An outside stress test of the method in Xu, O'Sullivan, Paek and Dobi, "Calibrate Globally,
Measure Everywhere: Scaling LLM-Based Prevalence Measurement Across A/B Experiments"
(arXiv 2602.16111), also described on the Pinterest Engineering blog on Dec 8, 2026.

Their method in one paragraph. Split an ML score into 10 equal-width bins. From one global,
score-weighted sample of LLM labels, estimate the share of harmful impressions in each bin.
For any experiment arm, multiply each bin's share of that arm's impressions by the bin's
prevalence and sum. No new labels per experiment. The dashboard reads the daily
treatment-minus-control difference and tests it with a sign test over days.

## What I can and cannot test

I have no Pinterest data. I cannot say anything about Pinterest's real experiments,
its real prevalence, or whether any launch decision was right or wrong.

Real: 2M public comments (Civil Comments, CC0) and their human annotations.
Built by me: the score model. Simulated: users, impressions, days and every treatment.
Text comments stand in for images. Annotator votes stand in for the LLM judge.

So the claim I can make is narrow: under stated simulated conditions, with a real
score-to-label relationship, this is where the estimator holds and where it does not.

## The question

The paper states the key assumption itself: the score-to-prevalence mapping holds across arms.
If a treatment changes what kind of content sits inside a bin, the mapping no longer holds
for that arm.

1. How wrong is the surrogate's treatment-minus-control difference when that happens?
2. Does the day-level sign test keep its false-alarm rate when the same users come back every day?
3. What is the cheapest set of labels that repairs the difference?

## Setup

All values are in `config.yaml`, committed with this file.

Estimand. Delta = prevalence(treatment) - prevalence(control), in absolute points, over all
impressions in the 14 days. An impression's harm value is the item's annotator fraction
(the expected answer of one random annotator). This mirrors the paper, where the LLM judge
is the reference. The oracle is this value computed on every impression.

Judge. A label is one Bernoulli draw from the item's annotator fraction. Labels are noisy
but unbiased for the estimand.

Prevalence. Harmful-majority items are thinned so that about 1.5% of items are harmful
(primary). The paper's illustrative categories sit near 1.3% and 3.6%.

Users. 10,000 per arm, random assignment, 14 days. Each user has a fixed activity level and
a fixed taste group that tilts what they see toward or away from high-harm content.
The same users return every day. Item popularity gets a daily shock shared by both arms.

Treatments.
- A/A: no change.
- Edge filter: remove items with score >= 0.70 (on a bin edge, as in the paper's Experiment A).
- Mid-bin filter: remove items with score >= 0.75 (inside a bin).
- Report removal: remove items that were reported; report chance rises with true harm,
  not with the score.
- Demotion (exploratory): down-weight items by (1 - score)^2.

Methods.
- M1, surrogate as published: 10 equal-width bins; 10,000 calibration labels drawn before the
  experiment with probability proportional to impressions x score; Hansen-Hurwitz bin
  prevalence; daily deltas; two-sided sign test on the count of positive days.
  The paper does not give the exact sign-test formula. I use the exact binomial test and say so.
- M2, same estimate, user-level test: standard error from users as clusters
  (ratio linearization), z-test. Calibration table held fixed.
- M3, label reuse (no new labels): the difference estimated only from calibration-sample items,
  weighted by how differently the two arms showed them. Alarm = M3 and M1 disagree at 5%
  (bootstrap over sampled items).
- M4, targeted labels: n new labels on items sampled with probability proportional to
  |d_i| x sqrt(f_i (1 - f_i)), where d_i is the item's impression share in treatment minus
  control and f_i its bin prevalence. Estimate = surrogate delta + mean of d_i (Y_i - f_i) / q_i.
  One label serves both arms. Items shown equally cost nothing.
- M5, uniform labels: the same n, split evenly, sampled by impressions within each arm,
  combined with the surrogate by prediction-powered inference (tuned lambda).

n is 500, 2,000 or 10,000 in total. 400 replications per scenario. Each replication redraws
users, impressions, calibration sample and labels.

## Hypotheses and pass/fail rules

Intervals are 95% percentile bootstrap intervals over replications.
"Ratio" = mean surrogate delta / mean oracle delta.

H1. The surrogate holds where the paper says it should.
Edge filter: ratio between 0.90 and 1.10. Pass if the whole interval is inside.

H2a. Mid-bin filter: the surrogate understates the reduction. Pass if the interval's upper end is below 0.90.
H2b. Report removal: the surrogate misses most of the reduction. Pass if the upper end is below 0.50.

H3a. A/A: the day-level sign test (M1) alarms too often. Pass if the lower end of the
false-alarm interval is above 10% at a nominal 5%.
H3b. A/A: the user-level test (M2) is honest. Pass if its false-alarm rate is between 3% and 7.5%.

H4. Label reuse (M3) flags report removal with no new labels.
Pass if the alarm fires in at least 50% of report-removal replications and at most 7.5% of A/A replications.

H5. Targeted labels (M4), n = 2,000, report removal:
(a) RMSE of delta at most half of M1's;
(b) RMSE at most half of M5's at the same n;
(c) A/A false-alarm rate at most 7.5%.
Pass needs all three.

Exploratory, no pass/fail: demotion; the n = 500 and n = 10,000 budgets; power for a 2% and 5%
relative change.

## Robustness, run whatever the results are

- Item prevalence 0.3% and 3.5%.
- 100 equal-width bins and 10 quantile bins (quantile bins are the authors' stated next step).
- Taste spread 0, 0.25, 1.0. H3a depends on my simulated user persistence, so this one matters most.
- 28 days. Calibration sample 50,000.
- Harm defined as majority vote instead of annotator fraction.

## Reporting

- Every number comes from `results.json`, written by the code.
- Failed hypotheses are reported next to passed ones, with the same weight.
- A decision table (missed regressions and false alarms per 400 experiments) will use an assumed
  mix of treatment types. That mix is my assumption and will be labeled as one.
- Any change to this plan after results exist goes in a dated addendum below, with the reason.

## What would make me conclude the method is fine as published

H2a and H2b fail (ratios near 1) and H3a fails (sign test near 5% at every taste spread).
I will say so plainly if that is the result.

## Addendum 1 (2026-12-09, after data preparation, before any experiment code existed)

Seen so far: only the item table (score distribution and annotator fractions by score bin). No experiment has been simulated.

1. Prevalence. The estimand is the mean annotator fraction. Thinning only the harmful-majority items to 1.5%
   left that mean at 6.4%, because many items have a small non-zero fraction. That is far above the paper's
   1 to 4% range. Change: thin every item with a non-zero fraction, at one common rate, so the mean annotator
   fraction is about 1.5% (robustness: 0.3% and 3.5%). The hypotheses do not change.
2. Item pool. Each replication uses a fixed random pool of 300,000 items, to keep run time practical.
3. Calibration sampling. Draws are with replacement, so the Hansen-Hurwitz estimator is exact, with weight
   impressions x max(score, 0.01). The floor stops near-zero scores from producing huge weights.
   The paper samples without replacement from a far larger population, where the two are close.
4. User taste. The taste axis is the standardized logit of 0.5 x score + 0.5 x annotator fraction.
5. Labels belong to items. An item gets one judge label per replication, shared by every method that samples it.

## Addendum 2 (2026-12-09, after the first full run of 400 replications)

The first full run is kept as it was in `results/first_pass/`. Its verdicts stand: H1 pass, H2a fail,
H2b fail, H3a pass, H3b pass, H4 fail, H5 fail. Nothing below changes them.

What I saw. The two label-based methods alarmed too often with no real change: M3 14%, M4 12% (n = 2,000).

Cause. Their standard errors counted label sampling plus the user-level variance of the surrogate.
They left out the user-level variance of the correction itself. Both estimates can be written as a
difference of two arm means of an item-level value g:
- M4: g_i = f_i + m_i (Y_i - f_i) / (n q_i), where m_i is how many times item i was drawn.
- M3 gap: h_i = m_i (Y_i - f_i) / (n_cal p_i).
So the same user-cluster formula used for M2 applies, with g or h in place of f.

Change, post hoc. Tests for M3 and M4 use that user-level variance (the correct one when there is no
real change). A conservative version that adds label-sampling variance on top is reported next to it.
I checked the change on the first 140 replications before running the rest, so this is a correction
made after seeing results. I report the corrected rates as post hoc and I do not re-score H4 or H5.

Reproducibility check: the rerun reproduces every first-pass number exactly (same seeds, max difference 0).

Also fixed now, before the robustness runs:
- Robustness runs use four treatments (A/A, edge filter, mid-bin filter, report removal). Demotion stays in the primary run only.
- The early 60-replication look at taste spread 0 and 0.25 is replaced by full 200-replication runs with new draws.
- Small-effect runs (exploratory): report removal with coefficient 0.07 and 0.03, demotion with gamma 0.035 and 0.014,
  sized from a 3-replication trial to land near 5% and 2% relative change. 200 replications.

## Addendum 3 (2026-12-10, after an independent review of the finished work)

No rerun; wording and one caveat.

- The user-level variance in Addendum 2 is right for M3 (its weights are fixed before the experiment). For M4 it is conservative: the sampling
  probabilities depend on the experiment's own impressions, and across the 400 A/A runs the standard error is wider than the observed spread of
  the estimate. M4's A/A alarm rate is therefore safe and its reported power is understated. The exact figure is in the README.
- "Quantile bins are the authors' stated next step" above refers to the blog post. The paper's future work lists adaptive, non-uniform and quantile buckets.
- The pool is 1.8M comments (the train split), not 2M.
