-- How does the daily pace compare within each calendar month?
WITH counts AS (
    SELECT month, COUNT(arrest_date) AS arrests
    FROM generate_series(TIMESTAMP '2023-01-01', TIMESTAMP '2026-03-01',
                         INTERVAL 1 MONTH) AS months(month)
    LEFT JOIN arrests ON date_trunc('month', arrest_date) = month
    GROUP BY month
)
SELECT month::DATE AS month, arrests,
       date_diff('day', month, LEAST(month + INTERVAL 1 MONTH, TIMESTAMP '2026-03-11')) AS observed_days,
       arrests / observed_days AS arrests_per_day,
       month = TIMESTAMP '2026-03-01' AS partial_month
FROM counts ORDER BY month;
