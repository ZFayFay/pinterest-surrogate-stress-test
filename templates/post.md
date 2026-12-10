# Stress-testing Pinterest's surrogate safety metric on public data

## I rebuilt Pinterest's safety metric on public data. It gets filters right, and misses about half the effect when harmful posts are removed through user reports.

![cover](figures/cover.png)

Pinterest runs tens of thousands of A/B tests a year. About 400 of them can change how much harmful content people see. To know which ones, you would have to label content in every test, and that would take tens of millions of labels. This week their data science team described a shortcut on the Pinterest Engineering blog, based on a paper from February. They label one sample of content, once, and reuse those labels in every test.

I rebuilt that shortcut on public data. Before running anything I wrote down seven predictions, each with a pass or fail rule. I got {{npass}} of {{nh}} right. The method did better than I expected on the job it was built for. It also missed about half of the improvement when harmful posts were removed through user reports. And its day-by-day test raised a false alarm in {{sign}} of my experiments where nothing had changed. The target is 5%. The fix I had planned did not work, and a simpler one did.

I did not use any Pinterest data. The comments and the human labels on them are real. They come from Civil Comments, a public dataset. The users, the impressions and the experiments are simulated by me. So I can say how the method behaves under the conditions I set. I cannot say anything about Pinterest's real experiments.

## What they built

The paper is "Calibrate Globally, Measure Everywhere" by Zehao Xu, Kevin O'Sullivan, Tony Paek and Attila Dobi.

Every piece of content already has a score from a safety model. A high score means the model thinks it is likely harmful. The team cuts that score into ten bins. They take one sample of content, weighted toward high scores, and an LLM labels each item as harmful or not. From those labels they work out the share of harmful views in each bin. Pinterest calls that share prevalence.

That table of ten rates is all they need. For any group in an A/B test, they count how many views fell in each bin, multiply by that bin's rate, and add it up. It is one SQL join, and it needs no new labels.

A dashboard then follows the gap between treatment and control day by day. To decide if the gap is real, it uses a sign test, which counts how many days the gap was positive and how many it was negative. The paper does not give the exact formula, so I used the standard one. The authors state the assumption behind all of this clearly. The link between score and harm has to be the same in both groups.

## Why it should work, and when it should not

A wrong table hurts less than you would think. Say bin 3 is really 14% harmful and the table says 12%. Both groups get the same error, so most of it cancels when you take the difference.

The error does not cancel when the treatment changes what is inside a bin. Say the treatment removes the worst items from bin 3 and keeps the mild ones. The table still counts every bin-3 view in that group at 12%. So the method should catch any change that acts on the score, and it should miss changes that do not.

## The setup

I trained a simple text model on 300,000 comments to play the role of the safety score. I kept another 300,000 comments as the content people see. Each comment comes with the share of human annotators who found it toxic. In my setup a label is the vote of one random annotator. That makes the labels noisy, as an LLM's labels are.

I reduced the amount of toxic content until {{ctl}} of views in the control group were harmful. The paper's example numbers are 3.6 to 3.8%. Each simulated experiment has 10,000 users per group and runs 14 days. Every user comes back every day and has a fixed taste, so some users always see more borderline content than others. Real users come and go and change over time. My simulation leaves that out.

I ran 400 simulated experiments for each of five treatments:

- An A/A test, where both groups get the same experience.
- A filter that removes everything scoring 0.70 or more, which is exactly the edge of a bin.
- A filter at 0.75, which is in the middle of a bin.
- A demotion, which shows high-score items less often.
- Removal of items that users reported. Here the chance of a report depends on how harmful the item really is, not on its score.

## What happened

![ratio](figures/fig1_ratio.png)

When the treatment acted on the score, the method did what the authors say. For the filter at 0.70 it reported {{edge}} times the true reduction. For demotion it reported {{dem}} times. I had predicted that the filter at 0.75 would come in below 0.90, because the table cannot see inside a bin. I was wrong. It came in at {{mid}}. The bins are narrow enough that it hardly matters.

The method reads a little high in all three cases. The paper shows the same thing in its own filter experiment, where the shortcut reported a drop of 1.03 points and the labeled check found 0.70. The authors mark those numbers as illustrative.

Removing reported items is where it breaks. Harmful views really fell by {{rep_true}}. The method reported {{rep_seen}} of that drop. Reported items are worse than the average item in their bin. When they are removed, the group gets better in a way the score cannot show. I had predicted the method would catch less than half, so by my own rule this prediction failed. The exact share depends on settings I chose. Across all my runs it went from {{rep_lo_p}} to {{rep_hi_p}}. What holds in every run is the direction. It also works the other way. If a change brings back content that is worse than its score suggests, the method would report too small an increase.

![false alarms](figures/fig2_false_alarms.png)

The sign test is the part I would most like to see checked on real traffic. In my A/A experiments the two groups were treated the same. The sign test still raised an alarm in {{sign}} of them. It is designed to allow 5%.

The reason is that the same users stay in the same group every day. Suppose the treatment group happens to get users who see a bit more harmful content. Then it looks a bit worse on Monday, on Tuesday, and on every day after that. The sign test counts fourteen bad days as fourteen separate pieces of evidence. They are really one piece of evidence, repeated. A test that compares users, not days, raised an alarm {{user}} of the time on the same data.

The false alarms were small. The typical one was a gap of {{fa_rel}} of the harmful-content rate, and it would be much smaller with Pinterest's traffic. But more traffic should not make them less frequent, because the gap between groups and the daily noise both shrink at the same pace.

How often this happens depends on how much users differ from each other and stay that way. I had to make that number up. With no such difference the sign test almost never alarmed ({{sign0}}). With half my default it alarmed {{sign025}} of the time. With double it alarmed {{sign1}} of the time. I do not know where Pinterest sits on that scale.

The paper reports one experiment where nothing should change, a small UI change, and the sign test correctly stayed quiet. In another experiment a labeled check found the same 0.16-point drop as the shortcut, but could not call it significant. The day-by-day test did call it significant. The authors read that as the test being more sensitive, and they may be right. From outside I cannot tell if a drop that size is bigger than the normal difference between two groups of users. An A/A study on real traffic would answer it.

## The fix I planned, and the one that won

![rmse](figures/fig3_rmse.png)

My plan was to label a few thousand random items in each experiment and use them to correct the shortcut. The method for that is called prediction-powered inference. It did not work. With 2,000 random labels, the typical error on the reported-items case was {{e5}} of the true change. With no new labels at all it was {{e1}}. Harmful content is too rare. A random sample does not contain enough of it.

Two other ideas did work. Both start from one fact. The two groups see mostly the same items, so the only labels that matter are on items the two groups saw at different rates.

The first idea is to label only those items. With 2,000 labels picked that way, the error fell from {{e1}} to {{e4}}. That is {{f54}} times better than random labels.

The second idea costs nothing. The sample Pinterest already labeled contains some of those items. I gave each of those labels a weight based on how differently the two groups saw the item. With zero new labels the error fell from {{e1}} to {{e3}}. It also works as a warning light. It flagged the reported-items case in {{a3rep}} of experiments and raised a false alarm in {{a3}}.

One caution about that second idea. My content is a fixed set of 300,000 items, and 10,000 labels cover a good part of what both groups saw. With billions of items that change every day, I expect it to work less well.

I also got my own statistics wrong along the way. In my first full run, those two methods raised false alarms in {{fp3}} and {{fp4}} of A/A tests, so both failed my rules. My error bars ignored that the same users come back every day. That is the same mistake I had just found in the sign test. After fixing it the rates are {{a3}} and {{a4}}. A later check showed the fix went too far for the first idea. Its error bars are now about {{m4_wide}} wider than they need to be. The repository keeps the first run and records that the fix came after I had seen the results.

## What I take from it

Labeling once and reusing the table is a good design. When the change acts on the score, my rebuild agrees with the paper.

I would change two things, and both are cheap. First, test the gap by comparing users, not days. It costs nothing, and it does not depend on any number I had to make up. Second, use the labels already in hand to check, in each experiment, whether the two groups differ inside a bin. The whole method rests on that assumption, and it can be checked with no new labels.

I work in marketing measurement, and the same problem shows up there. A marketing mix model is the cheap estimate that covers every channel. A geo lift test, where you switch ads off in some regions, is the expensive check you can only afford in a few places. The cheap estimate works until something changes inside a channel that the model cannot see.

If you use a shortcut metric like this one, try the A/A check first. Take past experiments where nothing should have moved, and count how often your test says something did.

*Code, pre-registration and every number: [github.com/ZFayFay/pinterest-surrogate-stress-test](https://github.com/ZFayFay/pinterest-surrogate-stress-test). Method: Xu, O'Sullivan, Paek and Dobi, [Calibrate Globally, Measure Everywhere](https://arxiv.org/abs/2602.16111), and the [Pinterest Engineering post](https://medium.com/pinterest-engineering/how-pinterest-scales-safety-measurement-across-thousands-of-a-b-experiments-1d588b772f1e). Data: Civil Comments (Jigsaw, CC0). Prediction-powered inference: Angelopoulos et al., Science 2023.*
