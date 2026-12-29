# Reports

An analysis of these guardrails from 29 December 2026: what was wrong, how far they can improve, and how the new check was tested.

| Report | In one line |
| --- | --- |
| [1. What to improve](1-what-to-improve.md) | Only 1 of the 13 rules had an automated check, and an agent could switch it off |
| [2. Can it be 50x better?](2-can-it-be-50x-better.md) | About 40x fewer known mistakes got through a prototype, but no maximum can be proven |
| [3. Test report](3-test-report.md) | 8 of 124 attacks get past the new check, down from 113 |

The new check is in [pull request #3](https://github.com/HassanNasir-Code/Roblox-Agent-GuardRails/pull/3).

## At a glance

![Bar chart of attacks missed out of 124: the original check missed 113, the prototype 24, and pull request 3 misses 8.](images/attacks-missed.svg)

**The main problem:** the old check could be switched off by the pull request it was judging.

![An agent adds a bad file, adds itself to guardrails.json as an allowed owner, and opens a pull request. The check reads the edited rules, passes, and the bad code reaches main.](images/old-check.svg)

**The fix:** the copy of the check on `main` does the judging. A second job goes red when guardrail files change.

![A pull request starts two jobs, verify and guardrail-files. Clean changes go to you for review and merging. A broken rule or a changed guardrail file gives a red check.](images/new-check.svg)

**What is still open:** names built while the game runs, a CI workflow that can be rewritten until `main` is protected, and approved files that are trusted. [See the full list](3-test-report.md#known-gaps-that-remain).

## About the pictures

The diagrams were made with [Archify](https://github.com/tt-a1i/archify). Their editable sources are in [`images/source`](images/source). The two charts were drawn from the test results and formulas in the reports.
