-- How does monthly arrest volume change? March 2026 is partial.
WITH monthly AS (
    SELECT month, COUNT(arrest_date) AS arrests
    FROM generate_series(TIMESTAMP '2023-01-01', TIMESTAMP '2026-03-01',
                         INTERVAL 1 MONTH) AS months(month)
    LEFT JOIN arrests ON date_trunc('month', arrest_date) = month
    GROUP BY month
), compared AS (
    SELECT *, lag(arrests) OVER (ORDER BY month) AS previous_month FROM monthly
)
SELECT month::DATE AS month, arrests, previous_month,
       100.0 * (arrests - previous_month) / NULLIF(previous_month, 0) AS change_pct,
       month = TIMESTAMP '2026-03-01' AS partial_month
FROM compared ORDER BY month;
