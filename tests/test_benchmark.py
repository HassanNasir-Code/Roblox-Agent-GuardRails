import json
import unittest
from pathlib import Path
from benchmarks.run import evaluate

ROOT = Path(__file__).resolve().parents[1]

class BenchmarkTests(unittest.TestCase):
    def test_confusion_matrix(self):
        cases = [
            {"id": "tp", "path": "src/A.luau", "source": 'game:GetService("DataStoreService")', "reject": True},
            {"id": "fp", "path": "src/A.luau", "source": 'game:GetService("DataStoreService")', "reject": False},
            {"id": "tn", "path": "src/A.luau", "source": "", "reject": False},
            {"id": "fn", "path": "src/A.luau", "source": "", "reject": True},
        ]
        result = evaluate(cases, [])
        self.assertEqual(result["counts"], dict(tp=1, tn=1, fp=1, fn=1))
        self.assertEqual(result["mismatches"], ["fp", "fn"])

    def test_existing_baseline_does_not_regress(self):
        cases = json.loads((ROOT / "benchmarks/cases.json").read_text())
        owners = json.loads((ROOT / "guardrails.json").read_text())["datastore_owners"]
        result = evaluate(cases, owners)
        self.assertTrue(set(result["mismatches"]) <= {"comment", "string", "constant_alias", "property"})
        self.assertEqual(result["total"], 9)
