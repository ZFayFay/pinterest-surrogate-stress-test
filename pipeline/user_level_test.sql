-- The change this project argues for: test the pooled delta with users as the unit, not days.
-- Each arm's prevalence is a ratio (sum of surrogate values / impressions); its variance comes from
-- per-user residuals x_u - R * n_u (ratio linearization).
CREATE OR REPLACE TABLE metric_user_level AS
WITH per_user AS (
    SELECT i.arm, i.user_id, SUM(c.prevalence) AS x, COUNT(*) AS n
    FROM impressions i
    JOIN items it USING (item_id)
    JOIN calibration c ON c.bin = LEAST(CAST(FLOOR(it.score * 10) AS INTEGER), 9)
    GROUP BY i.arm, i.user_id
),
arm AS (
    SELECT arm, SUM(x) / SUM(n) AS r, SUM(n) AS n_total, COUNT(*) AS users FROM per_user GROUP BY arm
),
var AS (
    SELECT p.arm, a.r,
           SUM(POWER(p.x - a.r * p.n, 2)) / POWER(a.n_total, 2) * a.users / (a.users - 1) AS v
    FROM per_user p JOIN arm a USING (arm)
    GROUP BY p.arm, a.r, a.n_total, a.users
)
SELECT t.r - c.r AS delta,
       SQRT(t.v + c.v) AS se,
       (t.r - c.r) / SQRT(t.v + c.v) AS z
FROM var t, var c
WHERE t.arm = 'treatment' AND c.arm = 'control';
