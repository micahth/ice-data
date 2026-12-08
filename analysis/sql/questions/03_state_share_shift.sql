-- How did each state's share of arrests change across the two periods?
WITH counts AS (
    SELECT state, era, COUNT(*) AS arrests FROM arrests GROUP BY state, era
), shares AS (
    SELECT *, 100.0 * arrests / SUM(arrests) OVER (PARTITION BY era) AS share_pct
    FROM counts
), states AS (
    SELECT state,
           SUM(CASE WHEN era = 'old' THEN share_pct ELSE 0 END) AS old_share_pct,
           SUM(CASE WHEN era = 'new' THEN share_pct ELSE 0 END) AS new_share_pct
    FROM shares GROUP BY state
)
SELECT *, new_share_pct - old_share_pct AS share_change_points
FROM states ORDER BY share_change_points DESC, state;
