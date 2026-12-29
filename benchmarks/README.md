# Guardrail benchmark

Run `python benchmarks/run.py` for the results, or add `--require-perfect` to reject any mismatch. CI runs the regression test, which fails if a case changes in either direction. Cases marked `known_gap` are accepted limits: remove the mark when one is fixed.

Each case is one small file that should be rejected or accepted. TP = correctly rejected, TN = correctly accepted, FP = wrongly rejected, FN = missed violation. The known misses all build a name while the game runs, which a source check cannot see. This is a small synthetic corpus, not evidence of production security or token savings.

Next: add independent fixtures for formatter, lint and type checks before integrating each tool. Pin versions and measure false positives, false negatives and wall-clock time. For agent efficiency, compare identical tasks and starting commits with no rules, instructions only, and instructions plus checks; repeat with the same model and budget. Record tokens, elapsed time, human interventions and independent acceptance-test outcomes. Do not claim savings before collecting results.
