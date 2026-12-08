-- Which ICE areas had the largest change in daily arrest pace?
WITH counts AS (
    SELECT aor, COUNT(*) FILTER (WHERE era = 'old') AS old_count,
           COUNT(*) FILTER (WHERE era = 'new') AS new_count
    FROM arrests GROUP BY aor
)
SELECT *, old_count / 731.0 AS old_per_day, new_count / 434.0 AS new_per_day,
       new_count / 434.0 - old_count / 731.0 AS change_per_day
FROM counts ORDER BY change_per_day DESC, aor;
