"""Monte Carlo validation of the statistical procedures (answers the review requests for
a parameter-recovery / type-I-error / power / coverage check).

For many simulated experiments with KNOWN truth we run the same tests and intervals that the
pipeline uses and record:
  * type-I error  : rejection rate of each one-sided test at alpha* when there is NO effect
  * power         : rejection rate under the encoded effect (odds ratio and median shift from the config)
  * CI coverage   : share of intervals containing the true value
        - Newcombe CI for the risk difference
        - bootstrap CI for the Hodges-Lehmann shift (fewer replications: it is slower)

Usage:
    python src/validate_pipeline.py --config configs/config_sample.yaml

Outputs reports/validation_summary.json and reports/validation_summary.md.
The data here are simulated BY DESIGN: this checks the methods, it is not a study of people.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import yaml
from scipy import stats

from analysis_extra import hodges_lehmann, hodges_lehmann_ci, newcombe_diff_ci


def draw_experiment(rng, n, p_n, p_u, med_n, med_u, sigma_n, sigma_u):
    clicks_n, clicks_u = rng.random(n) < p_n, rng.random(n) < p_u
    t_n = rng.lognormal(np.log(med_n), sigma_n, n)
    t_u = rng.lognormal(np.log(med_u), sigma_u, n)
    return clicks_n.astype(int), clicks_u.astype(int), t_n, t_u


def run(cfg: dict) -> dict:
    s, a, v = cfg["simulation"], cfg["analysis"], cfg["validation"]
    rng = np.random.default_rng(cfg["experiment"]["random_seed"] + 2)
    alpha_star = a["alpha"] / a["n_tests"]
    logit0 = np.log(s["neutral_click_prob"] / (1 - s["neutral_click_prob"]))
    p_n = s["neutral_click_prob"]
    p_u_alt = 1 / (1 + np.exp(-(logit0 + np.log(s["urgent_click_odds_ratio"]))))
    sig_n, sig_u = 0.45, 0.5
    scenarios = {
        "null (no effect)": dict(p_u=p_n, med_u=s["neutral_median_time_sec"]),
        "alternative (encoded effect)": dict(p_u=p_u_alt, med_u=s["urgent_median_time_sec"]),
    }

    # truth for the Hodges-Lehmann shift: median of independent pairwise differences (large draw)
    big = np.random.default_rng(12345)
    true_hl = {}
    for name, sc in scenarios.items():
        tu = big.lognormal(np.log(sc["med_u"]), sig_u, 2_000_000)
        tn = big.lognormal(np.log(s["neutral_median_time_sec"]), sig_n, 2_000_000)
        true_hl[name] = float(np.median(tu - tn))

    rows = []
    for name, sc in scenarios.items():
        true_rd = sc["p_u"] - p_n
        for n in v["n_per_group_grid"]:
            rej_click = rej_time = cover_rd = 0
            for _ in range(v["reps"]):
                cn, cu, tn, tu = draw_experiment(rng, n, p_n, sc["p_u"], s["neutral_median_time_sec"], sc["med_u"], sig_n, sig_u)
                x_u, x_n = int(cu.sum()), int(cn.sum())
                _, pc = stats.fisher_exact([[x_u, n - x_u], [x_n, n - x_n]], alternative=a["click_alternative"])
                _, pt = stats.mannwhitneyu(tu, tn, alternative=a["time_alternative"])
                rej_click += pc < alpha_star
                rej_time += pt < alpha_star
                lo, hi = newcombe_diff_ci(x_u, n, x_n, n, a["ci_level"])
                cover_rd += lo <= true_rd <= hi
            row = {"scenario": name, "n_per_group": n, "reps": v["reps"],
                   "rejection_rate_click_H1b": rej_click / v["reps"],
                   "rejection_rate_time_H1a": rej_time / v["reps"],
                   "coverage_newcombe_risk_difference": cover_rd / v["reps"], "true_risk_difference": true_rd,
                   "true_hodges_lehmann_shift_sec": true_hl[name]}
            if n in v["coverage_n_grid"]:               # bootstrap interval coverage (slower, fewer reps)
                cov = 0
                for _ in range(v["coverage_reps"]):
                    _, _, tn, tu = draw_experiment(rng, n, p_n, sc["p_u"], s["neutral_median_time_sec"], sc["med_u"], sig_n, sig_u)
                    lo, hi = hodges_lehmann_ci(tu, tn, v["coverage_boot"], a["ci_level"], rng)
                    cov += lo <= true_hl[name] <= hi
                row["coverage_hl_bootstrap"] = cov / v["coverage_reps"]
                row["coverage_reps"] = v["coverage_reps"]
            rows.append(row)
    return {"alpha_star": alpha_star, "model": {"neutral_click_prob": p_n, "urgent_click_prob_alt": float(p_u_alt),
            "median_time_neutral": s["neutral_median_time_sec"], "median_time_urgent_alt": s["urgent_median_time_sec"],
            "lognormal_sigma": [sig_n, sig_u]}, "results": rows}


def to_markdown(res: dict) -> str:
    out = [f"Monte Carlo validation (alpha* = {res['alpha_star']}). Simulated by design; checks the methods only.\n",
           "| Scenario | n/group | Reject H1b (click) | Reject H1a (time) | Coverage Newcombe | Coverage HL bootstrap |",
           "|---|---|---|---|---|---|"]
    for r in res["results"]:
        cov = f"{r['coverage_hl_bootstrap']:.3f}" if "coverage_hl_bootstrap" in r else "-"
        out.append(f"| {r['scenario']} | {r['n_per_group']} | {r['rejection_rate_click_H1b']:.3f} | "
                   f"{r['rejection_rate_time_H1a']:.3f} | {r['coverage_newcombe_risk_difference']:.3f} | {cov} |")
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description="Monte Carlo validation of the analysis procedures")
    ap.add_argument("--config", default="configs/config_sample.yaml")
    ap.add_argument("--outdir", default="reports")
    args = ap.parse_args()
    cfg = yaml.safe_load(open(args.config, encoding="utf-8"))
    res = run(cfg)
    out = Path(args.outdir); out.mkdir(parents=True, exist_ok=True)
    (out / "validation_summary.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    md = to_markdown(res)
    (out / "validation_summary.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
