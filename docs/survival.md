# Exploratory detention-stay survival analysis

This exploratory analysis describes recorded stay durations for system and
capacity planning, not individual risk scoring. A stay can span facility
transfers, and a recorded book-out is not necessarily a release into the
community. It is separate from the published results and their reproduction
runner.

## Results

The July 24, 2026 files contain 1,087,417 stay records. The incident cohort
includes 449,997 stays beginning January 1, 2025 through March 11, 2026;
390,244 had a recorded book-out before March 12, and 59,753 had no recorded
end. The remaining 637,420 records were outside the cohort. Stays, not people,
are the unit of analysis.

Kaplan–Meier estimates the proportion remaining in a recorded stay as 47.5% at
30 days, 18.3% at 90 days and 7.3% at 180 days. These estimates assume
non-informative censoring; incomplete records or changing data coverage can
violate that assumption. Greenwood standard errors do not adjust for repeat
stays by the same person.

The exploratory Cox model associates a 30-day later admission with a book-out
hazard ratio of 1.017 (95% person-clustered interval 1.017–1.018). This is
descriptive, not causal, and **should not be interpreted as a constant effect**:
the proportional-hazards diagnostic rejected equal admission-date slopes
across follow-up windows (Wald chi-square 173.6, 2 degrees of freedom,
p < .001). Estimated hazard ratios were 1.019 for days 0–30, 1.010 for days
30–90 and 1.032 after day 90. Longer follow-up is available only for earlier
admissions, so these comparisons can also reflect changes in data completeness.

As a sensitivity check, treating all 59,753 missing ends as book-outs at the
cutoff, rather than censored observations, changed the overall hazard ratio to
1.073. This is a deliberately extreme assumption, not observed book-outs, a
confidence bound, or evidence that those people left then. The difference
shows that the estimate depends on how missing ends are handled.

Aggregate outputs are in [analysis/survival_results](../analysis/survival_results/):
cohort counts, Kaplan–Meier summaries, Cox coefficients, interval-specific
slopes, the proportional-hazards test and censoring sensitivity. Extremely
small p-values can underflow to zero in CSV output; `log10_p_value` preserves
their magnitude.

## Cohort and methods

Records with missing stay identifiers, invalid starts, invalid or pre-admission
ends, or missing person identifiers are excluded and counted. Repeated stay
IDs with identical person and date fields are deduplicated; conflicting fields
stop the analysis. Recorded book-outs before March 12 are events; missing or
later book-outs are administratively censored at the start of March 12. Missing
book-outs are assumed to remain under observation until cutoff, not proved to
be ongoing detentions. Older starts are excluded because of uncertainty in
open records. This is a different estimand and rule from stint-level ADP.

The Cox model uses admission date per 30 days since January 1, 2025 as its sole
covariate, Efron ties, and person-clustered sandwich standard errors. The
proportional-hazards diagnostic fits separate slopes over 0–30, 30–90 and over
90 days, then tests slope equality using a person-clustered joint Wald test.
These diagnostic windows were not preregistered.

## Reproduce

Hydrate the two July 24 stay files with Git LFS. They are separate from the four
checksum-verified published-pipeline inputs:

```bash
git lfs pull --include="data/detention_stays_2026-07-24_part*.csv" --exclude=""
unset ICE_DATA_DIR
python analysis/survival.py --output-dir /tmp/ice-survival
```

The files used here are pinned at repository revision
`567f05f1c5bcda7fb43163487a8bd6eb8c8067eb`. Their LFS SHA-256 hashes are
`d9359f68595ebef0c4baf530e20776c8200bc8f0762de1a20a059ad84c4f84a4` (part 1)
and `1e7adffd01be10d9a222fbba9a1e4b808ce999a15da3b705f93f51886cb1203c`
(part 2). The output also includes the full event-time Kaplan–Meier curve.
An alternative parquet source can be selected with `ICE_DATA_DIR`, but it is
a different data vintage and will not reproduce these numbers.
