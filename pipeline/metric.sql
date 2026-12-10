-- Experiment job, as in the paper: per arm and day, sum over bins of impression share x bin prevalence.
-- Averaging the bin prevalence over impressions is the same sum.
CREATE OR REPLACE TABLE metric_daily AS
WITH scored AS (
    SELECT i.day, i.arm, c.prevalence
    FROM impressions i
    JOIN items it USING (item_id)
    JOIN calibration c ON c.bin = LEAST(CAST(FLOOR(it.score * 10) AS INTEGER), 9)
),
arm_day AS (
    SELECT day, arm, AVG(prevalence) AS surrogate_prevalence, COUNT(*) AS impressions
    FROM scored GROUP BY day, arm
)
SELECT t.day,
       c.surrogate_prevalence AS control,
       t.surrogate_prevalence AS treatment,
       t.surrogate_prevalence - c.surrogate_prevalence AS delta
FROM arm_day t JOIN arm_day c ON t.day = c.day AND t.arm = 'treatment' AND c.arm = 'control'
ORDER BY t.day;
