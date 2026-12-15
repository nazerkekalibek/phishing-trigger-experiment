"""Extended analysis added in response to peer review.

Everything here supports the two pre-specified tests in process_data.py:
  * exclusions by reason and group, participant flow (assigned -> excluded -> analysed)
  * effect sizes with NAMED confidence-interval methods:
        risk difference  : Newcombe hybrid-score CI (method 10) and percentile bootstrap
        risk ratio       : Katz log-method CI
        odds ratio       : Woolf logit CI
        decision time    : Hodges-Lehmann shift with percentile-bootstrap CI, Cliff's delta
  * decision time reported separately for click / no-click responses
  * sensitivity of both tests to alternative exclusion windows
  * manipulation check (perceived urgency and credibility), exploratory
  * Holm step-down decisions next to Bonferroni
  * power and sample-size planning (two proportions; log-time as a proxy for Mann-Whitney)
All bootstrap resampling is seeded through the generator passed in by the caller.
"""
import math

import numpy as np
import pandas as pd
from scipy import stats


# --------------------------------------------------------------------------- #
# Exclusions and participant flow
# --------------------------------------------------------------------------- #
REASONS = ["status_not_ok", "missing_value", "time_below_min", "time_above_max"]


def exclusion_reason(row: pd.Series, cfg: dict) -> str:
    """First failing rule, in a fixed order, so every row has exactly one reason."""
    d, g = cfg["data"], cfg["guardrails"]
    if row[d["status_column"]] != "ok":
        return "status_not_ok"
    t, c = row[d["time_column"]], row[d["click_column"]]
    if pd.isna(t) or pd.isna(c):
        return "missing_value"
    if t < g["min_time_sec"]:
        return "time_below_min"
    if t > g["max_time_sec"]:
        return "time_above_max"
    return "valid"


def exclusions_by_reason(evaluation: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Condition-by-reason table: assigned, each exclusion reason, analysed."""
    d = cfg["data"]
    reason = evaluation.apply(lambda r: exclusion_reason(r, cfg), axis=1)
    tab = pd.crosstab(evaluation[d["group_column"]], reason)
    for col in REASONS + ["valid"]:
        if col not in tab.columns:
            tab[col] = 0
    tab = tab[REASONS + ["valid"]].rename(columns={"valid": "analysed"})
    tab.insert(0, "assigned", tab.sum(axis=1))
    tab["excluded"] = tab[REASONS].sum(axis=1)
    return tab.reset_index()


# --------------------------------------------------------------------------- #
# Effect sizes with named CI methods
# --------------------------------------------------------------------------- #
def _wilson(x: int, n: int, z: float):
    p = x / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return centre - half, centre + half


def newcombe_diff_ci(x_t: int, n_t: int, x_c: int, n_c: int, level: float = 0.95):
    """Newcombe (1998) hybrid-score CI for p_treatment - p_control."""
    z = stats.norm.ppf(1 - (1 - level) / 2)
    p_t, p_c = x_t / n_t, x_c / n_c
    l_t, u_t = _wilson(x_t, n_t, z)
    l_c, u_c = _wilson(x_c, n_c, z)
    d = p_t - p_c
    return d - math.sqrt((p_t - l_t) ** 2 + (u_c - p_c) ** 2), d + math.sqrt((u_t - p_t) ** 2 + (p_c - l_c) ** 2)


def risk_ratio_ci(x_t, n_t, x_c, n_c, level=0.95):
    """Katz log-method CI; Haldane-Anscombe 0.5 correction when a cell is zero."""
    if min(x_t, x_c, n_t - x_t, n_c - x_c) == 0:
        x_t, x_c, n_t, n_c = x_t + .5, x_c + .5, n_t + 1, n_c + 1
    rr = (x_t / n_t) / (x_c / n_c)
    se = math.sqrt(1 / x_t - 1 / n_t + 1 / x_c - 1 / n_c)
    z = stats.norm.ppf(1 - (1 - level) / 2)
    return rr, math.exp(math.log(rr) - z * se), math.exp(math.log(rr) + z * se)


def odds_ratio_ci(x_t, n_t, x_c, n_c, level=0.95):
    """Woolf logit CI; Haldane-Anscombe correction when a cell is zero."""
    a, b, c, d = x_t, n_t - x_t, x_c, n_c - x_c
    if min(a, b, c, d) == 0:
        a, b, c, d = a + .5, b + .5, c + .5, d + .5
    orr = (a * d) / (b * c)
    se = math.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    z = stats.norm.ppf(1 - (1 - level) / 2)
    return orr, math.exp(math.log(orr) - z * se), math.exp(math.log(orr) + z * se)


def hodges_lehmann(t_t, t_c) -> float:
    """Median of all pairwise differences (treatment - control): location-shift estimate
    that matches the Mann-Whitney test."""
    return float(np.median(np.subtract.outer(np.asarray(t_t, float), np.asarray(t_c, float))))


def hodges_lehmann_ci(t_t, t_c, n_boot: int, level: float, rng: np.random.Generator, chunk: int = 200):
    t_t, t_c = np.asarray(t_t, float), np.asarray(t_c, float)
    out = []
    for start in range(0, n_boot, chunk):
        m = min(chunk, n_boot - start)
        it = rng.integers(0, len(t_t), (m, len(t_t)))
        ic = rng.integers(0, len(t_c), (m, len(t_c)))
        diffs = t_t[it][:, :, None] - t_c[ic][:, None, :]
        out.append(np.median(diffs.reshape(m, -1), axis=1))
    boots = np.concatenate(out)
    lo, hi = np.percentile(boots, [(1 - level) / 2 * 100, (1 + level) / 2 * 100])
    return float(lo), float(hi)


def effect_sizes(clean: pd.DataFrame, cfg: dict, rng: np.random.Generator) -> dict:
    d, a = cfg["data"], cfg["analysis"]
    ctrl = clean[clean[d["group_column"]] == d["control_group"]]
    trt = clean[clean[d["group_column"]] == d["treatment_group"]]
    x_t, n_t = int(trt[d["click_column"]].sum()), len(trt)
    x_c, n_c = int(ctrl[d["click_column"]].sum()), len(ctrl)
    nc_lo, nc_hi = newcombe_diff_ci(x_t, n_t, x_c, n_c, a["ci_level"])
    rr, rr_lo, rr_hi = risk_ratio_ci(x_t, n_t, x_c, n_c, a["ci_level"])
    orr, or_lo, or_hi = odds_ratio_ci(x_t, n_t, x_c, n_c, a["ci_level"])
    t_t, t_c = trt[d["time_column"]].to_numpy(float), ctrl[d["time_column"]].to_numpy(float)
    hl = hodges_lehmann(t_t, t_c)
    hl_lo, hl_hi = hodges_lehmann_ci(t_t, t_c, a["bootstrap_n"], a["ci_level"], rng)
    u, _ = stats.mannwhitneyu(t_t, t_c, alternative="two-sided")
    cliffs = 2 * u / (len(t_t) * len(t_c)) - 1                  # equals the rank-biserial correlation
    prob_superiority = float((np.subtract.outer(t_t, t_c) < 0).mean() + 0.5 * (np.subtract.outer(t_t, t_c) == 0).mean())
    return {
        "clicks": {"urgent": f"{x_t}/{n_t}", "neutral": f"{x_c}/{n_c}"},
        "risk_difference": {"estimate": x_t / n_t - x_c / n_c, "ci_method": "Newcombe hybrid score (method 10)",
                            "ci": [nc_lo, nc_hi]},
        "risk_ratio": {"estimate": rr, "ci_method": "Katz log method", "ci": [rr_lo, rr_hi]},
        "odds_ratio": {"estimate": orr, "ci_method": "Woolf logit method", "ci": [or_lo, or_hi]},
        "decision_time": {
            "hodges_lehmann_shift_sec": hl, "hl_ci_method": "percentile bootstrap (resampling each group)",
            "hl_ci": [hl_lo, hl_hi],
            "cliffs_delta": float(cliffs), "rank_biserial": float(cliffs),
            "prob_urgent_faster": prob_superiority,
        },
    }


def times_by_response(clean: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Decision time reported separately for click and no-click responses."""
    d = cfg["data"]
    g = clean.groupby([d["group_column"], d["click_column"]])[d["time_column"]]
    out = g.agg(n="size", median="median", q1=lambda x: x.quantile(.25), q3=lambda x: x.quantile(.75)).reset_index()
    return out.rename(columns={d["click_column"]: "response_clicked"})


# --------------------------------------------------------------------------- #
# Sensitivity to the exclusion window
# --------------------------------------------------------------------------- #
def sensitivity(evaluation: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    d, a = cfg["data"], cfg["analysis"]
    rows = []
    for lo, hi in a.get("sensitivity_windows", [[1, 120]]):
        ok = (evaluation[d["status_column"]] == "ok") & evaluation[[d["time_column"], d["click_column"]]].notna().all(axis=1)
        sub = evaluation[ok & evaluation[d["time_column"]].between(lo, hi)]
        ctrl = sub[sub[d["group_column"]] == d["control_group"]]
        trt = sub[sub[d["group_column"]] == d["treatment_group"]]
        if len(ctrl) < 2 or len(trt) < 2:
            rows.append({"window_sec": f"{lo}-{hi}", "n_control": len(ctrl), "n_treatment": len(trt)})
            continue
        x_t, x_c = int(trt[d["click_column"]].sum()), int(ctrl[d["click_column"]].sum())
        _, p_click = stats.fisher_exact([[x_t, len(trt) - x_t], [x_c, len(ctrl) - x_c]], alternative=a["click_alternative"])
        _, p_time = stats.mannwhitneyu(trt[d["time_column"]], ctrl[d["time_column"]], alternative=a["time_alternative"])
        rows.append({"window_sec": f"{lo}-{hi}", "n_control": len(ctrl), "n_treatment": len(trt),
                     "click_rate_control": x_c / len(ctrl), "click_rate_treatment": x_t / len(trt), "p_click": p_click,
                     "median_time_control": float(ctrl[d["time_column"]].median()),
                     "median_time_treatment": float(trt[d["time_column"]].median()), "p_time": p_time})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Manipulation check and multiplicity
# --------------------------------------------------------------------------- #
def manipulation_check(clean: pd.DataFrame, cfg: dict):
    d = cfg["data"]
    cols = [c for c in ("urgency_rating", "credibility_rating") if c in clean.columns]
    if not cols or clean[cols].isna().all().all():
        return None
    out = {}
    for col in cols:
        sub = clean.dropna(subset=[col])
        ctrl = sub[sub[d["group_column"]] == d["control_group"]][col].to_numpy(float)
        trt = sub[sub[d["group_column"]] == d["treatment_group"]][col].to_numpy(float)
        if len(ctrl) < 2 or len(trt) < 2:
            continue
        u, p = stats.mannwhitneyu(trt, ctrl, alternative="two-sided")
        out[col] = {"n_control": len(ctrl), "n_treatment": len(trt),
                    "median_control": float(np.median(ctrl)), "median_treatment": float(np.median(trt)),
                    "mean_control": float(ctrl.mean()), "mean_treatment": float(trt.mean()),
                    "p_two_sided_exploratory": float(p), "cliffs_delta": float(2 * u / (len(trt) * len(ctrl)) - 1)}
    return out or None


def holm_decisions(p_values: dict, alpha: float) -> dict:
    """Holm step-down: smallest p vs alpha/m, next vs alpha/(m-1), ... stop at first non-rejection."""
    items = sorted(p_values.items(), key=lambda kv: kv[1])
    m, rejected, still = len(items), {}, True
    for i, (name, p) in enumerate(items):
        still = still and (p < alpha / (m - i))
        rejected[name] = bool(still)
    return rejected


# --------------------------------------------------------------------------- #
# Power and sample size
# --------------------------------------------------------------------------- #
def power_two_proportions(p1: float, p2: float, n: float, alpha_one_sided: float) -> float:
    za = stats.norm.ppf(1 - alpha_one_sided)
    pb = (p1 + p2) / 2
    se0 = math.sqrt(2 * pb * (1 - pb) / n)
    se1 = math.sqrt(p1 * (1 - p1) / n + p2 * (1 - p2) / n)
    return float(stats.norm.cdf((abs(p2 - p1) - za * se0) / se1))


def n_per_group_two_proportions(p1: float, p2: float, power: float, alpha_one_sided: float) -> int:
    za, zb = stats.norm.ppf(1 - alpha_one_sided), stats.norm.ppf(power)
    pb = (p1 + p2) / 2
    n = (za * math.sqrt(2 * pb * (1 - pb)) + zb * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2 / (p2 - p1) ** 2
    return int(math.ceil(n))


def n_per_group_time(clean: pd.DataFrame, cfg: dict, power: float, alpha_one_sided: float):
    """Approximate n per group for the Mann-Whitney test using the standardized difference of
    log decision times (two-sample t-test formula divided by the Mann-Whitney ARE of 0.955)."""
    d = cfg["data"]
    lt = np.log(clean[d["time_column"]].to_numpy(float))
    g = clean[d["group_column"]].to_numpy()
    a, b = lt[g == d["treatment_group"]], lt[g == d["control_group"]]
    sp = math.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2))
    delta = abs(a.mean() - b.mean()) / sp if sp > 0 else float("nan")
    if not delta or math.isnan(delta):
        return None, delta
    za, zb = stats.norm.ppf(1 - alpha_one_sided), stats.norm.ppf(power)
    return int(math.ceil(2 * ((za + zb) / delta) ** 2 / 0.955)), float(delta)


def power_planning(clean: pd.DataFrame, cfg: dict) -> dict:
    d, a = cfg["data"], cfg["analysis"]
    alpha1 = a["alpha"] / a["n_tests"]
    target = a.get("target_power", 0.80)
    ctrl = clean[clean[d["group_column"]] == d["control_group"]][d["click_column"]].astype(float)
    trt = clean[clean[d["group_column"]] == d["treatment_group"]][d["click_column"]].astype(float)
    p_c = float(np.clip(ctrl.mean(), 0.05, 0.9))
    p_t = float(trt.mean())
    out = {"alpha_one_sided": alpha1, "target_power": target, "baseline_click_rate_used": p_c,
           "observed": {"p_control": float(ctrl.mean()), "p_treatment": p_t, "n_control": len(ctrl), "n_treatment": len(trt)},
           "grid": []}
    if abs(p_t - p_c) > 1e-9:
        out["observed"]["power_at_observed_n"] = power_two_proportions(p_c, p_t, min(len(ctrl), len(trt)), alpha1)
        out["observed"]["n_per_group_for_target_power"] = n_per_group_two_proportions(p_c, p_t, target, alpha1)
    for delta in (0.10, 0.15, 0.20, 0.30):
        p2 = min(p_c + delta, 0.99)
        out["grid"].append({"true_difference_pp": round(delta * 100), "p_control": p_c, "p_treatment": p2,
                            "n_per_group": n_per_group_two_proportions(p_c, p2, target, alpha1)})
    n_time, delta_time = n_per_group_time(clean, cfg, target, alpha1)
    out["decision_time"] = {"standardized_log_time_difference": delta_time, "n_per_group_for_target_power": n_time}
    return out


# --------------------------------------------------------------------------- #
# Orchestration
# --------------------------------------------------------------------------- #
def extended_analysis(evaluation: pd.DataFrame, clean: pd.DataFrame, tests: dict, cfg: dict,
                      rng: np.random.Generator) -> dict:
    p_b, p_a = tests["H1b_click_rate"]["p_value"], tests["H1a_decision_time"]["p_value"]
    flow = exclusions_by_reason(evaluation, cfg)
    return {
        "exclusions_by_reason": flow.to_dict(orient="records"),
        "effect_sizes": effect_sizes(clean, cfg, rng),
        "times_by_response": times_by_response(clean, cfg).to_dict(orient="records"),
        "sensitivity": sensitivity(evaluation, cfg).to_dict(orient="records"),
        "manipulation_check": manipulation_check(clean, cfg),
        "holm": holm_decisions({"H1b": p_b, "H1a": p_a}, cfg["analysis"]["alpha"]),
        "power_planning": power_planning(clean, cfg),
    }
