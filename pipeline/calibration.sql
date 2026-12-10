-- Calibration job. One global, score-weighted label sample -> prevalence per score bin.
-- Hansen-Hurwitz: each draw estimates the harmful impressions in its bin as pre_impressions * label / p.
CREATE OR REPLACE TABLE calibration AS
WITH binned AS (
    SELECT item_id, pre_impressions, LEAST(CAST(FLOOR(score * 10) AS INTEGER), 9) AS bin
    FROM items
),
num AS (
    SELECT b.bin, SUM(b.pre_impressions * d.label / d.p) / (SELECT COUNT(*) FROM calibration_draws) AS harmful_impressions
    FROM calibration_draws d JOIN binned b USING (item_id)
    GROUP BY b.bin
),
den AS (
    SELECT bin, SUM(pre_impressions) AS impressions FROM binned GROUP BY bin
)
SELECT den.bin,
       den.impressions,
       GREATEST(0, LEAST(1, COALESCE(num.harmful_impressions, 0) / NULLIF(den.impressions, 0))) AS prevalence
FROM den LEFT JOIN num USING (bin)
ORDER BY den.bin;
