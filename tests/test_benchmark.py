import json
import unittest
from pathlib import Path
from benchmarks.run import evaluate

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "benchmarks/config.json").read_text())

class BenchmarkTests(unittest.TestCase):
    def test_confusion_matrix(self):
        cases = [
            {"id": "tp", "path": "src/A.luau", "source": '--!strict\ngame:GetService("DataStoreService")', "reject": True},
            {"id": "fp", "path": "src/A.luau", "source": '--!strict\ngame:GetService("DataStoreService")', "reject": False},
            {"id": "tn", "path": "src/A.luau", "source": "--!strict", "reject": False},
            {"id": "fn", "path": "src/A.luau", "source": "--!strict", "reject": True},
        ]
        result = evaluate(cases, CONFIG)
        self.assertEqual(result["counts"], dict(tp=1, tn=1, fp=1, fn=1))
        self.assertEqual(result["mismatches"], ["fp", "fn"])

    def test_only_known_gaps_remain(self):
        cases = json.loads((ROOT / "benchmarks/cases.json").read_text())
        known_gaps = [case["id"] for case in cases if case.get("known_gap")]
        self.assertEqual(evaluate(cases, CONFIG)["mismatches"], known_gaps)
        self.assertGreaterEqual(len(cases), 150)
