"""Synthetic checks for the 287(g) event study and the pooled state forecast."""
import event_study_287g as es
import forecast_states as fs
import numpy as np
import pandas as pd
import pytest


def _synthetic_panel(effect=10.0, seed=0):
    rng = np.random.default_rng(seed)
    months = pd.period_range("2023-01", "2026-02", freq="M")
    states = [f"S{i:02d}" for i in range(30)]
    adoption = pd.Series(pd.NaT, index=states, dtype="period[M]")
    for i, s in enumerate(states[:18]):
        adoption[s] = pd.Period(["2025-02", "2025-03", "2025-05"][i % 3], "M")
    rows = []
    for s in states:
        level = rng.normal(0, 20)
        for t, m in enumerate(months):
            treated = pd.notna(adoption[s]) and m >= adoption[s]
            y = level + 0.5 * t + 3 * np.sin(t) + (effect if treated else 0) + rng.normal(0, 1)
            rows.append({"state": s, "month": m, "y": y})
    return pd.DataFrame(rows), adoption


def test_event_study_recovers_known_effect_with_flat_pretrends(monkeypatch):
    panel, adoption = _synthetic_panel(effect=10.0)
    monkeypatch.setitem(es.OUTCOMES, "y", "synthetic")
    path, summary = es.event_study(panel, "y", adoption, n_boot=499)
    assert summary["post_avg_0_6"] == pytest.approx(10, abs=1)
    assert summary["post_ci_low"] < 10 < summary["post_ci_high"]
    assert summary["pretrend_p"] > 0.05
    pre = path.loc[path.event_time.between(-12, -2), "estimate"]
    assert pre.abs().max() < 2
    assert path.loc[path.event_time == es.REFERENCE, "estimate"].item() == 0


def test_event_study_finds_nothing_when_there_is_nothing(monkeypatch):
    panel, adoption = _synthetic_panel(effect=0.0, seed=1)
    monkeypatch.setitem(es.OUTCOMES, "y", "synthetic")
    _, summary = es.event_study(panel, "y", adoption, n_boot=199)
    assert summary["post_ci_low"] < 0 < summary["post_ci_high"]


def test_adoption_uses_only_2025_task_force_agreements():
    agreements = pd.DataFrame({
        "state": ["AA", "AA", "BB", "BB", "CC", "DD"],
        "model": ["TFM", "TFM", "JEM", "TFM", "TFM", "TFM"],
        "signed": ["2008-01-01", "2025-03-04", "2025-02-01", "2025-06-30", "2025-01-10", "2026-05-01"],
    })
    out = es.adoption_months(agreements, ["AA", "BB", "CC", "DD", "EE"], last_month=pd.Period("2026-02", "M"))
    assert out["AA"] == pd.Period("2025-03", "M")  # the 2008 agreement predates the revived program
    assert out["BB"] == pd.Period("2025-06", "M")  # jail-model agreements do not count
    assert pd.isna(out["CC"])  # signed before January 20, 2025
    assert pd.isna(out["DD"])  # after the panel ends
    assert pd.isna(out["EE"])


def test_state_forecast_reads_only_the_past():
    months = pd.period_range("2023-01", "2024-06", freq="M")
    rng = np.random.default_rng(3)
    wide = pd.DataFrame(rng.poisson(50, size=(len(months), 6)).astype(float), index=months,
                        columns=list("ABCDEF"))
    predictions, _ = fs.backtest(wide, min_train=14)
    target = str(wide.index[15])
    changed = wide.copy()
    changed.iloc[15:] *= 10  # altering the target month and later must not move its forecast
    again, _ = fs.backtest(changed, min_train=14)

    def pick(d):
        return d[(d.month == target)].set_index(["state", "model"]).forecast.sort_index()

    pd.testing.assert_series_equal(pick(predictions), pick(again))
    last = predictions[(predictions.month == target) & (predictions.model == "last_month")].set_index("state")
    pd.testing.assert_series_equal(last.forecast, wide.iloc[14].rename("forecast"), check_names=False)
    assert (predictions.forecast >= 0).all()


def test_state_forecast_difference_model_at_variance_boundary():
    import statsmodels.formula.api as smf

    history = fs.load_panel().loc[:"2025-03"]
    predictions, params = fs.predict(history)
    history = history.rename_axis(index="month", columns="state")
    _, logy, growth = fs._training_rows(history)
    change = logy.diff()
    rows = pd.DataFrame({"dy": change.stack(future_stack=True),
                         "dy_lag": change.shift().stack(future_stack=True)}).reset_index()
    rows["g_lag"] = rows.month.map(growth.shift())
    pooled = smf.ols("dy ~ dy_lag + g_lag", rows.dropna()).fit().params
    expected = np.expm1(logy.iloc[-1] + pooled["Intercept"] + pooled["dy_lag"] * change.iloc[-1]
                        + pooled["g_lag"] * growth.iloc[-1]).clip(lower=0)

    np.testing.assert_allclose(predictions.hierarchical_ar_diff, expected, rtol=1e-5, atol=1e-5)
    assert params["diff_fit_status"] == "ok"


def test_bootstrap_weights_equal_recomputing_on_resampled_states(monkeypatch):
    """A draw's state counts must give the same paths as duplicating those states in the panel."""
    panel, adoption = _synthetic_panel(effect=5.0, seed=4)
    wide = panel.pivot(index="state", columns="month", values="y").sort_index()
    months, states = list(wide.columns), wide.index
    adopt = adoption.reindex(states)
    cohort_months = sorted(adopt.dropna().unique())
    pos = [months.index(e) for e in cohort_months]

    rng = np.random.default_rng(9)
    counts = rng.integers(0, 4, len(states)).astype(float)
    counts[[0, len(states) - 1]] = 1  # keep at least one adopter and one never-adopter
    Y, never = wide.to_numpy(), adopt.isna().to_numpy()
    cohorts = [(adopt == e).to_numpy() for e in cohort_months]
    weighted = es._att_paths(Y, pos, cohorts, never, counts)

    rows = np.repeat(np.arange(len(states)), counts.astype(int))
    duplicated = es._att_paths(Y[rows], pos, [c[rows] for c in cohorts], never[rows], np.ones(len(rows)))
    for lag in weighted:
        assert weighted[lag] == pytest.approx(duplicated[lag], nan_ok=True)


def test_cohort_count_ignores_cohorts_without_data():
    months = 8
    Y = np.arange(4 * months, dtype=float).reshape(4, months)
    Y[1, :] = np.nan  # the only state in the second cohort has no outcome data
    cohorts = [np.array([True, False, False, False]), np.array([False, True, False, False])]
    never = np.array([False, False, True, True])
    _, counts = es._att_paths(Y, [3, 3], cohorts, never, np.ones(4), return_counts=True)
    assert counts[0] == 1
