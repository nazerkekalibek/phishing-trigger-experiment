# Urgency Cues and Phishing Click Intention in Telegram-Style Messages

**A pilot experiment with an open, reproducible pipeline**

**Author:** Nazerke Kalibek ([@nazerkekalibek](https://github.com/nazerkekalibek)), Cybersecurity Program, Narxoz University · **Course:** Research Methods (final exam)

This repository contains everything needed to reproduce the paper in [`paper/`](paper/): the web instrument that collected the data, the raw pilot log, the analysis pipeline, the Monte Carlo validation and the figure scripts.

> **Data notice.** `data/raw/pilot_run.jsonl` is **real pilot data** (63 volunteers, source `pilot_classmates`). It is de-identified: it contains only random 6-character participant codes and responses, no names, contacts, IP addresses or timestamps. `data/raw/test_run.jsonl` and `data/sample/` are **synthetic** files (`"source": "simulated"`) used only to test the code. The notebook in `notebooks/` is a legacy Task 3 analysis of the synthetic data.

## Research question and hypotheses

Does a Telegram-style message that combines an account-blocking threat with a 10-minute deadline (the *urgent* message) change decision time and click intention compared with a *neutral* message?

| | Statement | Test (one-sided) |
|---|---|---|
| **H1a** | Decision time is **shorter** under the urgent message | Mann–Whitney U |
| **H1b** | Click intention is **higher** under the urgent message | Fisher exact |

Both tests use a Bonferroni-adjusted threshold α\* = 0.05 / 2 = 0.025. The urgent message combines two cues (threat and deadline), so results concern this composite cue, not urgency alone. Click *intention* on a static mock-up is measured, not an actual click.

## Pilot results (reproduced by the commands below)

63 volunteers were randomly assigned (34 neutral, 29 urgent). 11 were excluded, all for decision time < 1 s (10 neutral, 1 urgent), which breaches the prespecified 10 % guardrail in the neutral group. 52 were analysed (24 neutral, 28 urgent).

| Metric | Neutral | Urgent |
|---|---|---|
| Median decision time, s [95 % bootstrap CI] | 4.92 [3.35, 5.45] | 5.60 [4.03, 8.19] |
| Click intention | 8/24 (33.3 %) | 10/28 (35.7 %) |

| Hypothesis | Effect (95 % CI) | p (one-sided) | Decision at α\* = 0.025 |
|---|---|---|---|
| H1a, time | Hodges–Lehmann shift +1.53 s [−0.09, 3.51]; Cliff's δ = +0.29 (positive = urgent slower) | 0.965 | Not supported |
| H1b, clicks | Risk difference +2.4 pp [−22.6, 26.4] (Newcombe); RR 1.07; OR 1.11 | 0.546 | Not supported |

Manipulation check (exploratory): the urgent message was **not** rated more urgent (median 3 vs 2, p = 0.80) and was rated **less credible** (median 3 vs 1, p = 0.004). Conclusions are unchanged under alternative exclusion windows (1–120, 0.5–180, 2–90, 1–60 s). Full tables are written to `data/processed/` and `reports/`. Note: `tests_summary.json` gives a bootstrap CI for the risk difference, while the paper reports the Newcombe CI from `extended_results.json`.

## Quickstart (reproduce the numbers and figures)

Requires Python 3.12 (tested with 3.12.3).

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python src/main.py --config configs/config.yaml     # tests, CIs, effect sizes, tables, figures
python src/make_paper_figures.py                    # figures used in the paper
python src/validate_pipeline.py --config configs/config_sample.yaml   # Monte Carlo validation (slow)
```

Outputs: `data/processed/` (clean data, `tests_summary.json`, `extended_results.json`, exclusion and sensitivity tables), `reports/figures/`, `reports/validation_summary.md`. Docker: `docker build -t phishing-exp . && docker run --rm phishing-exp`.

To rebuild the raw log from collected result codes (one code per line in a local, git-ignored file):

```bash
python src/import_responses.py --input codes.txt --output data/raw/pilot_run.jsonl
```

## Repository structure

```
docs/index.html            web instrument (GitHub Pages); docs/pilot_protocol.md: stimuli, timer, randomization
docs/methodology_card.md   original plan (with amendment); docs/domain_model.md: STRIDE model
configs/                   config.yaml (real data), config_sample.yaml (synthetic + Monte Carlo)
data/raw/pilot_run.jsonl   real pilot log (JSONL, two rows per participant: practice, evaluation)
src/                       import_responses.py, process_data.py, analysis_extra.py, main.py,
                           validate_pipeline.py, simulate_data.py, visualize.py, make_paper_figures.py
paper/                     IEEE paper (LaTeX source, PDF, bibliography, figures)
reports/                   figures and Monte Carlo summary
notebooks/                 legacy synthetic analysis (Task 3)
```

### Raw log schema (`pilot_run.jsonl`)

`participant_id`, `group` (`neutral`/`urgent`), `phase` (`practice`/`evaluation`), `trial_index`, `decision_time_sec`, `clicked` (0/1), `telegram_use` (`<1h`, `1-3h`, `>3h`), `device`, `assignment` (`random`), `status`, `source`, `urgency_rating` and `credibility_rating` (1–5, evaluation row only).

## Method summary

* **Design:** randomized between-subjects, simple randomization (fair coin per participant, so group sizes differ). One practice message (excluded), then one evaluation message.
* **Decision time T:** `performance.now()` on the participant's device, from two animation frames after the message is painted to the tap on either button; both responses are timed identically; 0.01 s resolution; 120 s timeout.
* **Exclusions (fixed in advance):** status not `ok`, missing value, T < 1 s or T > 120 s; guardrail ≤ 10 % invalid per group.
* **Statistics:** Mann–Whitney U and Fisher exact (one-sided, α\* = 0.025); Hodges–Lehmann shift and median difference (percentile bootstrap, 5,000 resamples, seed 42), Cliff's δ, risk difference (Newcombe), RR and OR.
* **Monte Carlo validation:** 2,000 replications per cell (300 for coverage); type-I error 0.025–0.026 for the time test, power for clicks 0.25 at 30 per group.

## Limitations

Convenience sample of unknown security awareness; intention on a static mock-up, not behaviour; composite cue (a 2×2 threat × deadline design is future work); one trial per participant; failed manipulation check and unequal exclusions between groups; no formal ethics-board review. Sample-size plan: about 370 / 168 / 96 / 43 participants per group for click differences of 10 / 15 / 20 / 30 pp (80 % power).

## Ethics and privacy

Informed consent (18+, voluntary, can stop at any time), fictional messages with non-clickable `.example` links, debriefing at the end, no personal data collected, no trait-anxiety scale. Real participant files other than the de-identified `pilot_run.jsonl` must never be committed (see `.gitignore`).

## Citation / License

Please cite the paper in `paper/`. Code released for educational purposes.
