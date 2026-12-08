-- Among codes flagged for an activity or name change, which had the most post-comparison book-ins?
SELECT code, facility, state, operator_class, post_stints, pre_stints, change_type
FROM facility_activity
ORDER BY post_stints DESC, code;
