-- Which states recorded the most arrests in each calendar year?
WITH counts AS (
    SELECT year(arrest_date) AS year, state, COUNT(*) AS arrests
    FROM arrests GROUP BY year, state
)
SELECT *, DENSE_RANK() OVER (PARTITION BY year ORDER BY arrests DESC) AS state_rank
FROM counts ORDER BY year, state_rank, state;
