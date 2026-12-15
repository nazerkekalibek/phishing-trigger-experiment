"""Convert participant result codes collected from the pilot page (docs/index.html)
into the raw log used by the analysis pipeline (data/raw/pilot_run.jsonl).

Participants paste or send a code that looks like `PH1.eyJ2IjoxLC4uLn0`.
Put all received codes into one text file (one per line; a CSV exported from a
form also works, because codes are found with a regular expression), then run:

    python src/import_responses.py --input codes.txt --output data/raw/pilot_run.jsonl

The script is idempotent: it rebuilds the output from scratch on every run,
drops duplicate participants (keeps the first code) and rejects malformed codes,
printing a short report so nothing is lost silently.
"""
import argparse
import base64
import json
import re
from collections import Counter
from pathlib import Path

CODE_RE = re.compile(r"PH1\.[A-Za-z0-9_-]+")
GROUPS = {"neutral", "urgent"}
USE = {"<1h", "1-3h", ">3h"}
DEVICES = {"mobile", "desktop"}
STATUS = {"ok", "timeout"}
SOURCE = "pilot_classmates"


def decode(code: str) -> dict:
    body = code[len("PH1."):]
    body += "=" * (-len(body) % 4)
    return json.loads(base64.urlsafe_b64decode(body.encode("ascii")).decode("utf-8"))


def problems(p: dict) -> list[str]:
    """Return a list of validation problems (empty list = valid)."""
    out = []
    if p.get("v") not in (1, 2):
        out.append("unknown format version")
    if p.get("v") == 2:
        m = p.get("manip")
        if not isinstance(m, dict) or any(m.get(k) not in (1, 2, 3, 4, 5) for k in ("urg", "cred")):
            out.append("bad manipulation-check ratings")
    if not isinstance(p.get("pid"), str) or not p["pid"]:
        out.append("missing participant id")
    if p.get("group") not in GROUPS:
        out.append(f"bad group {p.get('group')!r}")
    if p.get("use") not in USE:
        out.append(f"bad telegram_use {p.get('use')!r}")
    if p.get("device") not in DEVICES:
        out.append(f"bad device {p.get('device')!r}")
    for phase in ("practice", "evaluation"):
        r = p.get(phase)
        if not isinstance(r, dict):
            out.append(f"missing {phase} record")
            continue
        if not isinstance(r.get("t"), (int, float)) or r["t"] < 0:
            out.append(f"{phase}: bad time")
        if r.get("c") not in (0, 1, None):
            out.append(f"{phase}: bad click value")
        if r.get("s") not in STATUS:
            out.append(f"{phase}: bad status")
    return out


def to_rows(p: dict) -> list[dict]:
    rows = []
    for idx, phase in enumerate(("practice", "evaluation")):
        r = p[phase]
        rows.append({
            "participant_id": p["pid"], "group": p["group"], "phase": phase, "trial_index": idx,
            "decision_time_sec": r["t"], "clicked": r["c"], "telegram_use": p["use"],
            "device": p["device"], "assignment": p.get("assign", "unknown"),
            "status": r["s"], "source": SOURCE,
            # manipulation check (version 2 codes only); recorded on the evaluation row
            "urgency_rating": (p.get("manip") or {}).get("urg") if phase == "evaluation" else None,
            "credibility_rating": (p.get("manip") or {}).get("cred") if phase == "evaluation" else None,
        })
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description="Import pilot result codes into the raw JSONL log")
    ap.add_argument("--input", required=True, help="text/CSV file containing the received codes")
    ap.add_argument("--output", default="data/raw/pilot_run.jsonl")
    args = ap.parse_args()

    text = Path(args.input).read_text(encoding="utf-8", errors="replace")
    codes = CODE_RE.findall(text)
    seen, rows_out, rejected, dupes = set(), [], [], 0
    groups, devices = Counter(), Counter()

    for code in codes:
        try:
            p = decode(code)
        except Exception as exc:  # noqa: BLE001  (any decoding failure = reject)
            rejected.append((code[:18] + "...", f"cannot decode ({type(exc).__name__})"))
            continue
        issues = problems(p)
        if issues:
            rejected.append((p.get("pid", "?"), "; ".join(issues)))
            continue
        if p["pid"] in seen:
            dupes += 1
            continue
        seen.add(p["pid"])
        rows_out.extend(to_rows(p))
        groups[p["group"]] += 1
        devices[p["device"]] += 1

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for r in rows_out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Codes found in file : {len(codes)}")
    print(f"Imported participants: {len(seen)}  (rows written: {len(rows_out)})")
    print(f"Duplicates skipped   : {dupes}")
    print(f"Rejected             : {len(rejected)}")
    for pid, why in rejected:
        print(f"  - {pid}: {why}")
    print(f"By group             : {dict(groups)}")
    print(f"By device            : {dict(devices)}")
    print(f"Output               : {out}")


if __name__ == "__main__":
    main()
