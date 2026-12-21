# Guardrail benchmark

Run `python benchmarks/run.py` for a diagnostic baseline, or add `--require-perfect` to reject any mismatch. Existing CI runs the regression test, which allows only the four explicitly known baseline gaps. Remove each exception when fixed.

The nine cases measure only the DataStore ownership rule. TP = correctly rejected, TN = correctly accepted, FP = wrongly rejected, FN = missed violation. This is a small synthetic corpus, not evidence of production security or token savings.

Next: add independent fixtures for formatter, lint and type checks before integrating each tool. Pin versions and measure false positives, false negatives and wall-clock time. For agent efficiency, compare identical tasks and starting commits with no rules, instructions only, and instructions plus checks; repeat with the same model and budget. Record tokens, elapsed time, human interventions and independent acceptance-test outcomes. Do not claim savings before collecting results.
