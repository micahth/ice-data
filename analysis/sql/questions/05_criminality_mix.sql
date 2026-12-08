-- How did criminality categories change across periods?
WITH counts AS (
    SELECT era, criminality, COUNT(*) AS arrests
    FROM arrests GROUP BY era, criminality
)
SELECT *, 100.0 * arrests / SUM(arrests) OVER (PARTITION BY era) AS share_pct
FROM counts ORDER BY era, arrests DESC, criminality;
