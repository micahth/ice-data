"""Event study: state outcomes around each state's first 287(g) Task Force agreement of 2025.

The earlier state regressions picked their primary tests after looking at results. This design was
written down before it was run, and it ties the comparison to a dated policy change rather than to
a calendar-year split.

Policy date. ICE revived the 287(g) Task Force Model, which lets local police make immigration
arrests during routine work, in late January 2025. A state's adoption month is the month of its
first Task Force agreement signed on or after January 20, 2025. Agreements come from the Deportation
Data Project's 287(g) dataset (analysis/data/ice_287g_agreements.csv; provenance in
docs/reproduction.md). 36 states adopt between January and September 2025; 14 have no such
agreement by February 2026 and serve as the comparison group.

Estimator. A Callaway and Sant'Anna (2021) style event study, which avoids the bias of a plain
two-way fixed-effects event study when adoption is staggered and effects differ by cohort. For each
adoption cohort e (states adopting in the same month) and event time l:

    ATT(e, l) = [mean change in y from month e-1 to month e+l, adopting states in cohort e]
              - [same change in the 14 never-adopting states]

ATT(e, l) are averaged across cohorts for each l, weighted by cohort size. Event times -12..+9 are
reported; month e-1 is the reference. Uncertainty comes from 1,999 bootstrap resamples of states,
drawn separately from adopting and never-adopting states, so single-state cohorts (Texas adopts
alone in January 2025) are handled correctly. Intervals are bootstrap percentile intervals.

Pre-specified summaries:
  * pre-trend test: joint Wald test that event times -12..-2 are all zero (bootstrap covariance,
    small-sample F correction for the number of states);
  * post effect: average of event times 0..+6.

Outcomes: 100 * log arrest rate (the first stage: did arrests rise where local police were
deputized?), unemployment rate (pp), and 100 * log violent and property crime rates.

Sensitivity, also fixed in advance: adoption defined as the month a state's 2025-era Task Force
agreements reach 10, for states with weak single-agency adoption.

    python analysis/event_study_287g.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
RESULTS, DATA = HERE / "results", HERE / "data"
PROGRAM_START = pd.Timestamp("2025-01-20")
LEADS, LAGS = 12, 9
EVENT_TIMES = list(range(-LEADS, LAGS + 1))
REFERENCE = -1
PRE_TEST = list(range(-LEADS, -1))
POST_AVERAGE = list(range(7))
OUTCOMES = {
    "log_arrest_rate": "Arrest rate (log points ×100)",
    "unemp": "Unemployment rate (pp)",
    "log_violent": "Violent crime rate (log points ×100)",
    "log_property": "Property crime rate (log points ×100)",
}
DEFINITIONS = {"first_agreement": 1, "tenth_agreement": 10}
PRIMARY = "first_agreement"


def adoption_months(agreements, states, threshold=1, last_month=None):
    """Month each state's count of 2025-era Task Force agreements reaches `threshold` (NaT if never)."""
    signed = pd.to_datetime(agreements.signed)
    tfm = agreements.loc[(agreements.model == "TFM") & (signed >= PROGRAM_START)].assign(signed=signed)
    tfm = tfm.sort_values("signed")
    tfm["rank"] = tfm.groupby("state").cumcount() + 1
    reached = tfm.loc[tfm["rank"] == threshold].set_index("state").signed.dt.to_period("M")
    out = reached.reindex(states)
    if last_month is not None:
        out = out.where(out <= last_month)  # adoption after the panel ends is not observed
    return out


def load_panel():
    panel = pd.read_csv(RESULTS / "state_month_panel.csv")
    panel["month"] = pd.PeriodIndex(panel.month, freq="M")
    panel["log_arrest_rate"] = 100 * np.log((panel.arrests + 1) / panel["pop"] * 1e5)
    return panel


N_BOOT = 1999
SEED = 287


def _att_paths(Y, cohort_pos, cohorts, never, weights, return_counts=False):
    """Cohort-size-weighted ATT for every event time, given state weights (bootstrap counts).

    Y: states x months array (NaN where missing). cohort_pos: month position of each cohort.
    cohorts: list of boolean state masks, one per cohort. never: boolean mask of never-adopters.
    Weights are state counts, so a bootstrap draw gives the same answer as recomputing the
    estimator on a panel in which each resampled state appears that many times. With
    return_counts, also returns how many cohorts contribute to each event time.
    """
    n_months = Y.shape[1]
    out, counts = {}, {}
    for lag in EVENT_TIMES:
        if lag == REFERENCE:
            continue
        num = den = 0.0
        contributing = 0
        for pos, members in zip(cohort_pos, cohorts):
            t, b = pos + lag, pos + REFERENCE
            if not (0 <= t < n_months and 0 <= b < n_months):
                continue
            change = Y[:, t] - Y[:, b]
            ok = np.isfinite(change)
            wt, wc = weights * (members & ok), weights * (never & ok)
            if wt.sum() == 0 or wc.sum() == 0:
                continue
            att = (wt @ np.nan_to_num(change)) / wt.sum() - (wc @ np.nan_to_num(change)) / wc.sum()
            size = wt.sum()  # cohort mass in this state-resampling draw
            num, den = num + size * att, den + size
            contributing += 1
        out[lag] = num / den if den else np.nan
        counts[lag] = contributing
    return (out, counts) if return_counts else out


def event_study(panel, outcome, adoption, n_boot=N_BOOT, seed=SEED):
    wide = panel.pivot(index="state", columns="month", values=outcome).sort_index()
    months = list(wide.columns)
    Y = wide.to_numpy(dtype=float)
    states = wide.index
    adopt = adoption.reindex(states)
    observed = np.isfinite(Y).any(axis=1)
    never = (adopt.isna().to_numpy()) & observed
    cohort_months = sorted(adopt.dropna().unique())
    cohort_pos = [months.index(e) for e in cohort_months]
    cohorts = [(adopt == e).to_numpy() & observed for e in cohort_months]
    point, contributing = _att_paths(Y, cohort_pos, cohorts, never, np.ones(len(states)), return_counts=True)

    rng = np.random.default_rng(seed)
    treated_idx = np.flatnonzero(adopt.notna().to_numpy() & observed)
    control_idx = np.flatnonzero(never)
    draws = []
    for _ in range(n_boot):
        w = np.bincount(rng.choice(treated_idx, len(treated_idx)), minlength=len(states)) + \
            np.bincount(rng.choice(control_idx, len(control_idx)), minlength=len(states))
        draws.append(_att_paths(Y, cohort_pos, cohorts, never, w.astype(float)))
    draws = pd.DataFrame(draws)

    rows = [{"event_time": REFERENCE, "estimate": 0.0, "se": 0.0, "ci_low": 0.0, "ci_high": 0.0,
             "n_cohorts": 0}]
    for lag, est in point.items():
        d = draws[lag].dropna()
        rows.append({"event_time": lag, "estimate": est, "se": d.std(), "ci_low": d.quantile(0.025),
                     "ci_high": d.quantile(0.975), "n_cohorts": contributing[lag]})
    path = pd.DataFrame(rows).sort_values("event_time").reset_index(drop=True)

    pre_point = np.array([point[lag] for lag in PRE_TEST])
    pre_draws = draws[PRE_TEST].dropna().to_numpy()
    cov = np.cov(pre_draws, rowvar=False)
    wald = float(pre_point @ np.linalg.solve(cov, pre_point))
    k = len(PRE_TEST)
    # A Wald statistic built on a covariance estimated from G states over-rejects when k is not small
    # relative to G; the Hotelling-style correction F = (G - k) / (k (G - 1)) * W ~ F(k, G - k) fixes it.
    clusters = int(observed.sum())
    pre_f = (clusters - k) / (k * (clusters - 1)) * wald
    pre_p = float(stats.f.sf(pre_f, k, clusters - k))

    post_point = float(np.mean([point[lag] for lag in POST_AVERAGE]))
    post_draws = draws[POST_AVERAGE].mean(axis=1)
    post_se = float(post_draws.std())
    centred_post = post_draws - post_draws.mean()
    summary = {
        "outcome_key": outcome, "outcome": OUTCOMES[outcome], "n_state_months": int(np.isfinite(Y).sum()),
        "n_states": int(observed.sum()), "n_adopting_states": len(treated_idx),
        "n_never_states": int(never.sum()),
        "post_avg_0_6": post_point, "post_se": post_se,
        "post_ci_low": float(post_draws.quantile(0.025)), "post_ci_high": float(post_draws.quantile(0.975)),
        "post_p": float((centred_post.abs() >= abs(post_point)).mean()),
        "post_mde": float((1.96 + stats.norm.ppf(0.8)) * post_se),
        "pretrend_wald": wald, "pretrend_F": pre_f, "pretrend_df": k, "pretrend_p": pre_p, "n_boot": n_boot,
    }
    return path, summary


def run(panel, agreements):
    states = sorted(panel.state.unique())
    paths, summaries, cohorts = [], [], []
    for definition, threshold in DEFINITIONS.items():
        adoption = adoption_months(agreements, states, threshold, panel.month.max())
        cohorts.append(pd.DataFrame({"state": states, "definition": definition,
                                     "adoption_month": adoption.astype(str).replace("NaT", "")}))
        for outcome in OUTCOMES:
            path, summary = event_study(panel, outcome, adoption)
            family = "primary" if definition == PRIMARY else "sensitivity"
            paths.append(path.assign(outcome_key=outcome, definition=definition))
            summaries.append({"definition": definition, "inference_family": family, **summary})
    return pd.concat(paths), pd.DataFrame(summaries), pd.concat(cohorts)


def main():
    panel = load_panel()
    agreements = pd.read_csv(DATA / "ice_287g_agreements.csv")
    paths, summaries, cohorts = run(panel, agreements)
    paths.round(4).to_csv(RESULTS / "event_study_287g_paths.csv", index=False)
    summaries.round(4).to_csv(RESULTS / "event_study_287g_summary.csv", index=False)
    cohorts.to_csv(RESULTS / "event_study_287g_adoption.csv", index=False)
    cols = ["definition", "outcome", "n_adopting_states", "post_avg_0_6", "post_ci_low", "post_ci_high",
            "post_p", "post_mde", "pretrend_wald", "pretrend_p"]
    print(summaries[cols].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
