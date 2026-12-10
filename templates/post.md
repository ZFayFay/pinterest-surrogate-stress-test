# Stress-testing Pinterest's surrogate safety metric on public data

## I rebuilt the method from their paper on 300,000 real comments and simulated experiments. It tracked score-driven changes within {{edge_over}}, and saw {{rep_seen}} of a change that does not work through the score.

![cover](figures/cover.png)

Pinterest runs tens of thousands of A/B tests a year, and about 400 of them can change how much harmful content people see. Labeling every arm of every test would cost tens of millions of labels, so this week their data science team described a shortcut on the Pinterest Engineering blog, from a paper they put out in February: label once, globally, and reuse those labels in every experiment. The reused estimate is a surrogate, a cheap stand-in for the labeled metric. I rebuilt it from their paper on public data, wrote down seven predictions with pass/fail rules before running anything, and got {{npass}} of {{nh}} right. The method was better than I expected on the thing it was built for. In my simulation it also saw only {{rep_seen}} of a change that does not work through the score, and its day-by-day test raised false alarms in {{sign}} of my no-change experiments, against a 5% target. The fix I planned to propose lost to a simpler one.

Nothing here uses Pinterest data. The comments and their human annotations are real (Civil Comments, a public dataset). The users, impressions, days and treatments are simulated by me. So I can say how the estimator behaves under stated conditions. I cannot say anything about Pinterest's real experiments.

## What they built

The paper is "Calibrate Globally, Measure Everywhere" by Zehao Xu, Kevin O'Sullivan, Tony Paek and Attila Dobi. Every item already has a score from a safety classifier. They cut that score into ten bins, draw one score-weighted sample of items, have an LLM judge label them, and estimate the share of harmful impressions in each bin, which they call prevalence. That table is the whole calibration. For any experiment arm, the prevalence estimate is each bin's share of the arm's impressions times that bin's rate, summed. It is one SQL join and needs no new labels.

A dashboard then tracks treatment minus control day by day and tests the difference with a sign test, which counts how many days were positive and how many negative. The authors are open about the assumption underneath: the link between score and harm has to be the same in both arms of the experiment.

## Why it should work, and when it should not

The idea that makes this sound is that a wrong table hurts less than you would think. If bin 3 is really 14% harmful and the table says 12%, both arms inherit the same error, and most of it cancels in the difference. What does not cancel is a treatment that changes what sits inside a bin. If treatment removes the worst items from bin 3 and leaves the mild ones, the table still charges that arm 12% for every bin-3 impression. So the method should track any change that works through the score, and should miss changes that do not.

## The setup

I trained a simple text classifier on 300,000 comments to play the safety score, and kept a separate pool of 300,000 comments as the content. Each comment has a real fraction of annotators who found it toxic. A label in my world is one random annotator's vote, which makes the judge noisy, as an LLM judge is. I thinned the toxic content until control prevalence was {{ctl}} of impressions, inside the range of the paper's illustrative numbers. Each simulated experiment has 10,000 users per arm over 14 days. Users come back every day and have persistent tastes, so some see more borderline content than others.

I ran 400 simulated experiments for each of five treatments: an A/A test where both arms get the same experience, a filter at score 0.70 (on a bin edge), a filter at 0.75 (inside a bin), a demotion that shows high-score items less often, and removal of items that users reported, where the chance of a report depends on how harmful the item really is and not on its score.

## What happened

![ratio](figures/fig1_ratio.png)

On score-driven treatments the method did what the authors claim. For the edge filter the surrogate's reduction was {{edge}} times the true reduction, for demotion {{dem}}. I had predicted that the mid-bin filter would fall below 0.90 because the table cannot see inside a bin. I was wrong, because the ratio came out at {{mid}}, and the bins are narrow enough that it barely matters.

Report removal is the blind spot. The true reduction in prevalence was {{rep_true}}. The surrogate saw {{rep_seen}} of it. Reported items are worse than their bin average, so removing them improves an arm in a way the score cannot show. I had predicted the surrogate would see less than half, so my own rule scores this as a failed prediction. The surrogate still missed {{rep_missed}} of the simulated improvement, and that is the result I would keep. The same logic runs in reverse. A change that brings back content which is worse than its score suggests would be understated by the same share.

![false alarms](figures/fig2_false_alarms.png)

The sign test is the part I would most like to see checked on real traffic. In my A/A experiments, with no difference between arms, it raised an alarm in {{sign}} of them, where the test is designed to allow 5%. The reason is that the same users are in the same arm every day. If the treatment arm happens to draw users who see slightly more harmful content, it is slightly worse on Monday, and on Tuesday, and on every day after. The sign test reads fourteen negative days as fourteen independent pieces of evidence. A test that treats the user as the unit raised an alarm {{user}} of the time on the same data.

How bad this is depends on how persistent users are, and that is a number I had to invent. With no persistence the sign test almost never alarmed ({{sign0}}). With half my default it alarmed {{sign025}} of the time, with double, {{sign1}}. Double the persistence also pushed the surrogate's overstatement of the filter from {{edge_over}} to {{edge1_over}}. I do not know where Pinterest sits on that scale.

The paper reports one null experiment, a UI change, where the sign test correctly stayed quiet. It also reports an experiment where the sign test found a significant 4% reduction that a direct labeled comparison could not confirm. The authors read that as sensitivity, and they may be right. In my simulation a false alarm leaves the same trace, so I cannot tell the two apart from outside. Only an A/A study on real traffic can separate them.

## The fix I planned, and the one that won

![rmse](figures/fig3_rmse.png)

My plan was to add a few thousand fresh labels per experiment and combine them with the surrogate through prediction-powered inference, a method that corrects a model's estimate with a small labeled sample. That plan lost: with 2,000 random labels, the typical error on report removal was {{e5}} of the true change, against {{e1}} for the surrogate with no labels at all. Harmful content is too rare for a random sample to find enough of it.

Two other ideas worked, and both start from the fact that labels belong to items. Both arms show mostly the same items, so the only labels that matter are on items the two arms showed at different rates. Sampling 2,000 labels that way cut the error from {{e1}} to {{e4}}, {{f54}} times better than random labels. Cheaper still, the calibration sample already contains such items. Reweighting those existing labels by how differently each arm showed them, with zero new labels, cut the error from {{e1}} to {{e3}}. It also works as an alarm, which flagged report removal in {{a3rep}} of experiments and {{a3}} of no-change experiments.

I got my own statistics wrong on the way. In my first full run those two label-based methods alarmed in {{fp3}} and {{fp4}} of A/A tests, so both failed my pre-registered rules. I had left the user-level variance of the correction out of the error bars, the same mistake I was criticizing in the sign test. With it included, the rates are {{a3}} and {{a4}}, against a 5% target. The repository keeps the first run and logs the correction as made after seeing results.

## What I take from it

Calibrating once and reusing the table is a good design, and on score-driven changes my rebuild agrees with the paper. The one change I would make first is to test the difference with users as the unit, because it costs nothing and does not depend on anything I had to invent. The second is to use the labels already in hand to check, for each experiment, whether the two arms differ inside a bin. That is the assumption the method rests on, and it can be tested with no new labels.

I come from marketing measurement, where the same structure shows up. A marketing mix model is the cheap estimate that covers every channel, and a geo lift test, which switches ads off in some regions, is the expensive truth you can afford in a few places. The cheap estimate is fine until the intervention changes what sits inside a bin, or inside a media channel.

If you run a surrogate metric of your own, try the A/A check first. Take past experiments where nothing should have moved and count how often your significance test fires.

*Code, pre-registration and every number: [github.com/ZFayFay/pinterest-surrogate-stress-test](https://github.com/ZFayFay/pinterest-surrogate-stress-test). Method: Xu, O'Sullivan, Paek and Dobi, [Calibrate Globally, Measure Everywhere](https://arxiv.org/abs/2602.16111), and the [Pinterest Engineering post](https://medium.com/pinterest-engineering/how-pinterest-scales-safety-measurement-across-thousands-of-a-b-experiments-1d588b772f1e). Data: Civil Comments (Jigsaw, CC0). Prediction-powered inference: Angelopoulos et al., Science 2023.*
