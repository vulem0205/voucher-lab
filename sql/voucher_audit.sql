-- Bind :summary to the saved aggregate JSON. No scores, labels or stored rates.
-- A = U only, B = R only. Each pair of cells is ordered [Z=0, Z=1].
WITH budgets AS (
    SELECT CAST(b.key AS INTEGER) AS pct,
           json_extract(:summary, '$.n') AS eligible,
           json_extract(b.value, '$.common') AS shared,
           json_extract(b.value, '$.cells') AS cells
    FROM json_each(:summary, '$.raw') AS b
    WHERE b.key IN ('5', '10', '20', '40')
), arms AS (
    SELECT pct, g.key AS cohort, a.key AS z,
           json_extract(a.value, '$.n') AS n,
           json_extract(a.value, '$.positives') AS y
    FROM budgets
    CROSS JOIN json_each(budgets.cells) AS g
    CROSS JOIN json_each(g.value) AS a
), gaps AS (
    SELECT pct, cohort, SUM(n) AS slots,
           MAX(CASE WHEN z = 1 THEN 1.0 * y / NULLIF(n, 0) END)
         - MAX(CASE WHEN z = 0 THEN 1.0 * y / NULLIF(n, 0) END) AS gap
    FROM arms
    GROUP BY pct, cohort
    HAVING COUNT(*) = 2 AND MIN(z) = 0 AND MAX(z) = 1
       AND MIN(typeof(n) = 'integer' AND typeof(y) = 'integer'
               AND y BETWEEN 0 AND n) = 1
), contrasts AS (
    SELECT b.pct, eligible, eligible * b.pct / 100 AS k, shared,
           u.slots AS swaps, 10000.0 * (u.gap - r.gap) AS per_swap
    FROM budgets AS b
    JOIN gaps AS u ON u.pct = b.pct AND u.cohort = 'A'
    JOIN gaps AS r ON r.pct = b.pct AND r.cohort = 'B'
    WHERE u.slots = r.slots AND u.slots + shared = eligible * b.pct / 100
      AND typeof(shared) = 'integer' AND shared >= 0
      AND typeof(eligible) = 'integer' AND eligible > 0
)
SELECT pct, k, shared, swaps, per_swap,
       CASE WHEN swaps = 0 THEN 0.0
            ELSE per_swap * swaps / eligible END AS per_eligible
FROM contrasts
ORDER BY pct;
