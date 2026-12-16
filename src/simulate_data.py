"""Generate a SYNTHETIC fixture (data/sample/pipeline_test_run.jsonl) for TESTING the pipeline only.

!! These numbers are made up. They are NOT research data and must never be reported as results. !!
Every record carries "source": "synthetic_test_only". The real data come from the pilot page
(docs/index.html) via `python src/import_responses.py`.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import yaml


def simulate(cfg: dict) -> list[dict]:
    s, d = cfg["simulation"], cfg["data"]
    rng = np.random.default_rng(cfg["experiment"]["random_seed"])
    n = s["n_per_group"]
    groups = np.array([d["control_group"]] * n + [d["treatment_group"]] * n)
    rng.shuffle(groups)
    use_levels = cfg["analysis"]["strata_order"]
    logit0 = np.log(s["neutral_click_prob"] / (1 - s["neutral_click_prob"]))
    b_urgent = np.log(s["urgent_click_odds_ratio"])
    rows = []
    for i, grp in enumerate(groups, start=1):
        pid, use = f"T{i:03d}", str(rng.choice(use_levels))
        base = {"participant_id": pid, "group": str(grp), "telegram_use": use, "device": "mobile",
                "assignment": "random", "source": "synthetic_test_only"}
        t_prac = rng.lognormal(np.log(s["neutral_median_time_sec"] * s["warmup_slowdown"]), 0.5)
        rows.append({**base, "phase": d["warmup_phase"], "trial_index": 0, "decision_time_sec": round(float(t_prac), 2),
                     "clicked": int(rng.random() < 1 / (1 + np.exp(-logit0))), "status": "ok"})
        urgent = grp == d["treatment_group"]
        p_click = 1 / (1 + np.exp(-(logit0 + (b_urgent if urgent else 0.0))))
        t = float(rng.lognormal(np.log(s["urgent_median_time_sec"] if urgent else s["neutral_median_time_sec"]), 0.5))
        clicked, status = int(rng.random() < p_click), "ok"
        if rng.random() < s["invalid_rate"]:
            status, clicked, t = "timeout", None, float(rng.uniform(121, 150))
        rows.append({**base, "phase": "evaluation", "trial_index": 1, "decision_time_sec": round(t, 2),
                     "clicked": clicked, "status": status})
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate synthetic TEST data (not research data)")
    ap.add_argument("--config", default="configs/config_sample.yaml")
    cfg = yaml.safe_load(open(ap.parse_args().config, encoding="utf-8"))
    out = Path(cfg["data"]["raw_path"]); out.parent.mkdir(parents=True, exist_ok=True)
    rows = simulate(cfg)
    with open(out, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"Wrote {len(rows)} synthetic TEST rows to {out}")


if __name__ == "__main__":
    main()
