import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.check import violations

def evaluate(cases, owners):
    counts = dict(tp=0, tn=0, fp=0, fn=0)
    mismatches = []
    for case in cases:
        actual = bool(violations(case["path"], case["source"], owners))
        expected = case["reject"]
        key = ("tp" if expected else "fp") if actual else ("fn" if expected else "tn")
        counts[key] += 1
        if actual != expected:
            mismatches.append(case["id"])
    return {"counts": counts, "mismatches": mismatches, "total": len(cases)}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--require-perfect", action="store_true")
    args = parser.parse_args()
    cases = json.loads((ROOT / "benchmarks/cases.json").read_text())
    owners = json.loads((ROOT / "guardrails.json").read_text())["datastore_owners"]
    if not cases or len({case["id"] for case in cases}) != len(cases):
        raise ValueError("Benchmark cases must be nonempty with unique IDs")
    if {case["reject"] for case in cases} != {True, False}:
        raise ValueError("Benchmark needs both allowed and prohibited cases")
    result = evaluate(cases, owners)
    print(json.dumps(result, indent=2))
    return int(args.require_perfect and bool(result["mismatches"]))

if __name__ == "__main__":
    raise SystemExit(main())
