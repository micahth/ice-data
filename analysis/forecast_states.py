"""Partially pooled (hierarchical) one-month-ahead forecasts of arrests by state.

The national forecasts have 14-57 evaluation months, too few to separate a small gain from luck.
Forecasting all 50 states at once gives 50 forecasts per month, and a model that pools across
states can borrow strength: small, noisy states lean on what the panel as a whole is doing.

Model (fixed before the first backtest was run; nothing below was tuned on backtest results):

    y[s,t] = log(arrests[s,t] + 1)
    y[s,t] = b0 + rho * y[s,t-1] + gamma * g[t-1] + u[s] + e[s,t],    u[s] ~ N(0, tau^2)

where g[t-1] is the national log growth from t-2 to t-1 (summed over the 50 states) and u[s] is a
state random intercept, fit by REML on every state-month up to the forecast origin. The forecast for
month T+1 is exp(b0 + rho*y[s,T] + gamma*g[T] + u_hat[s]) - 1, a conditional median, floored at 0.

Follow-up, added after the model above lost to the baseline and labelled as such in every output:
the same pooled model in first differences (dy[s,t] on dy[s,t-1] and g[t-1], state random
intercepts), which cannot mean-revert toward an old level. It was not tuned. Nelder-Mead avoids
unstable singular-covariance solutions in the default optimizer near the zero-variance boundary.

Baseline: each state's own last month. Primary metric: mean absolute log error across states, so
every state counts equally. Secondary: absolute error of the national total (sum of the 50 state
forecasts). Errors for the 50 states in one month are correlated, so tests use one averaged loss
differential per month (Diebold-Mariano with the Harvey-Leybourne-Newbold correction), not 50.

    python analysis/forecast_states.py
"""
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
MIN_TRAIN = 14  # months of history before the first forecast (the differences model needs three lags)
MODELS = ("last_month", "hierarchical_ar", "hierarchical_ar_diff")
FOLLOW_UP = {"hierarchical_ar_diff"}  # specified after seeing hierarchical_ar results


def load_panel(path=RESULTS / "state_month_panel.csv"):
    panel = pd.read_csv(path, usecols=["state", "month", "arrests"])
    panel["month"] = pd.PeriodIndex(panel.month, freq="M")
    wide = panel.pivot(index="month", columns="state", values="arrests").sort_index()
    if wide.isna().any().any():
        raise ValueError("State panel must have every state in every month")
    if not wide.index.equals(pd.period_range(wide.index.min(), wide.index.max(), freq="M")):
        raise ValueError("State panel must include every calendar month")
    return wide.astype(float)


def _training_rows(wide):
    """Long frame of y[s,t] with y[s,t-1] and national growth g[t-1]."""
    logy = np.log1p(wide)
    national = np.log(wide.sum(axis=1))
    growth = national.diff()
    long = pd.DataFrame({"y": logy.stack(future_stack=True),
                         "y_lag": logy.shift().stack(future_stack=True)}).reset_index()
    long["g_lag"] = long.month.map(growth.shift())
    return long.dropna(), logy, growth


def predict(history):
    """Forecasts for the month after `history` (months x states). Fits use `history` only."""
    if len(history) < MIN_TRAIN:
        raise ValueError(f"Need at least {MIN_TRAIN} months of history")
    history = history.rename_axis(index="month", columns="state")
    import statsmodels.formula.api as smf
    def fit_mixed(formula, data, method=None):
        with warnings.catch_warnings(record=True):
            warnings.simplefilter("always")
            fit = smf.mixedlm(formula, data, groups=data["state"]).fit(reml=True, method=method)
        status = "ok" if fit.converged else "no_convergence"
        try:
            intercepts = pd.Series({s: float(re.iloc[0]) for s, re in fit.random_effects.items()})
        except ValueError:  # state variance estimated at zero: complete pooling
            intercepts, status = pd.Series(0.0, index=history.columns), status + "; tau=0"
        return fit, intercepts.reindex(history.columns), status

    rows, logy, growth = _training_rows(history)
    last, g_now = logy.iloc[-1], growth.iloc[-1]
    fit, u, status = fit_mixed("y ~ y_lag + g_lag", rows)
    fe = fit.fe_params
    level = fe["Intercept"] + fe["y_lag"] * last + fe["g_lag"] * g_now + u

    change = logy.diff()
    drows = pd.DataFrame({"dy": change.stack(future_stack=True),
                          "dy_lag": change.shift().stack(future_stack=True)}).reset_index()
    drows["g_lag"] = drows.month.map(growth.shift())
    dfit, du, dstatus = fit_mixed("dy ~ dy_lag + g_lag", drows.dropna(), method="nm")
    dfe = dfit.fe_params
    diff = last + dfe["Intercept"] + dfe["dy_lag"] * change.iloc[-1] + dfe["g_lag"] * g_now + du

    out = pd.DataFrame({"last_month": history.iloc[-1],
                        "hierarchical_ar": np.clip(np.expm1(level), 0, None),
                        "hierarchical_ar_diff": np.clip(np.expm1(diff), 0, None)})
    params = {"rho": fe["y_lag"], "gamma": fe["g_lag"], "tau": float(np.sqrt(fit.cov_re.iloc[0, 0])),
              "fit_status": status, "diff_phi": dfe["dy_lag"], "diff_gamma": dfe["g_lag"],
              "diff_fit_status": dstatus}
    return out, params


def backtest(wide, min_train=MIN_TRAIN):
    """Expanding window: forecast each month from MIN_TRAIN onward using only earlier months."""
    rows, fits = [], []
    for stop in range(min_train, len(wide)):
        history, target = wide.iloc[:stop], wide.index[stop]
        forecasts, params = predict(history)
        fits.append({"month": str(target), **params})
        for model in MODELS:
            for state, value in forecasts[model].items():
                rows.append({"month": str(target), "state": state, "model": model,
                             "actual": wide.at[target, state], "forecast": value})
    out = pd.DataFrame(rows)
    out["error"] = out.forecast - out.actual
    out["log_error"] = np.log1p(out.forecast) - np.log1p(out.actual)
    return out, pd.DataFrame(fits)


def _dm(d):
    """Two-sided Diebold-Mariano test (HLN-corrected, one-step) on a loss differential series."""
    d = np.asarray(d, dtype=float)
    n = len(d)
    if n < 8 or d.std(ddof=1) == 0:
        return np.nan, np.nan
    stat = d.mean() / np.sqrt(d.var(ddof=1) / n) * np.sqrt((n - 1) / n)
    return stat, 2 * stats.t.sf(abs(stat), n - 1)


PERIODS = {"full": None, "2025_on": "2025-01"}


def evaluate(predictions):
    """State-level and national accuracy of each model against last_month, by period."""
    rows = []
    for period, start in PERIODS.items():
        block = predictions if start is None else predictions[predictions.month >= start]
        state = block.pivot_table(index=["month", "state"], columns="model", values="log_error").abs()
        monthly_state = state.groupby(level="month").mean()
        national = block.groupby(["month", "model"])[["forecast", "actual"]].sum()
        national_abs = (national.forecast - national.actual).abs().unstack()
        national_pct = (national_abs / national.actual.unstack()) * 100
        for model in MODELS:
            if model == "last_month":
                stat_s = p_s = stat_n = p_n = np.nan
            else:
                stat_s, p_s = _dm(monthly_state["last_month"] - monthly_state[model])
                stat_n, p_n = _dm(national_abs["last_month"] - national_abs[model])
            small = block[(block.model == model) & block.state.isin(small_states(block))]
            rows.append({
                "model": model, "specified": "after first results" if model in FOLLOW_UP else "before backtest",
                "period": period, "n_months": monthly_state.shape[0],
                "n_state_forecasts": int(state[model].notna().sum()),
                "state_mean_abs_log_error": state[model].mean(),
                "state_relative_to_last_month": state[model].mean() / state["last_month"].mean(),
                "months_model_better": int((monthly_state[model] < monthly_state["last_month"]).sum()),
                "states_model_better": int((state[model].groupby(level="state").mean()
                                            < state["last_month"].groupby(level="state").mean()).sum()),
                "small_state_mean_abs_log_error": small.log_error.abs().mean(),
                "state_dm_stat": stat_s, "state_dm_p": p_s,
                "national_mae": national_abs[model].mean(), "national_mape": national_pct[model].mean(),
                "national_relative_to_last_month": national_abs[model].mean() / national_abs["last_month"].mean(),
                "national_dm_stat": stat_n, "national_dm_p": p_n,
            })
    return pd.DataFrame(rows)


def small_states(block):
    """The 25 states with the fewest arrests over the evaluation block (a fixed, descriptive split)."""
    totals = block[block.model == "last_month"].groupby("state").actual.sum().sort_values()
    return list(totals.index[:25])


def main():
    wide = load_panel()
    predictions, fits = backtest(wide)
    metrics = evaluate(predictions)
    predictions.round(4).to_csv(RESULTS / "state_forecast_backtest.csv", index=False)
    fits.round(4).to_csv(RESULTS / "state_forecast_fits.csv", index=False)
    metrics.round(4).to_csv(RESULTS / "state_forecast_metrics.csv", index=False)
    print(metrics.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
