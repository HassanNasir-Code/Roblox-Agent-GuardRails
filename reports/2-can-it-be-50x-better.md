# Roblox Agent GuardRails: can it be 50x better?

29 December 2026 · [All reports](README.md)

> "Today" in this report means `main` at commit `760254d`. The prototype described here was later rewritten and became [pull request #3](https://github.com/HassanNasir-Code/Roblox-Agent-GuardRails/pull/3). See the [test report](3-test-report.md) for the final numbers.

## Answer

Protection can improve about 40x on known mistakes. It can't be proven that 40x, 50x or any other number is the maximum, and the tests below show why.

- **Protection:** a 124-line prototype cut missed violations from 81 to 2, out of 87 known attacks. Against 15 new attacks written to beat it, it still missed 12.
- **Efficiency:** no 50x gain was found. It would require 98% of the time spent on a task to be waste that guardrails can remove, and nobody has measured that yet.
- **Best next step:** build the stronger check and protect it, then measure real agent tasks before claiming a number.

## Protection: what got through

Each attack is a small change that breaks a rule in `AGENTS.md`. "Missed" means the checks still passed.

| Test | Attacks | Missed today | Missed by prototype |
| --- | --- | --- | --- |
| Round 1: ordinary mistakes and simple dodges | 51 | 49 | 0 |
| Round 2: aimed at the first prototype, which was then patched | 26 | 25 | 2 |
| Changing the guardrail files to hide a violation | 10 | 7 | 0 |
| **Known attacks, total** | **87** | **81** | **2** |
| Round 3: aimed at the patched prototype | 15 | 15 | 12 |

Most of today's misses are rules with no check at all. On DataStoreService alone, the one rule that is checked today, rounds 1 and 2 went from 29 missed out of 32 to 0.

Before patching, the first prototype missed 20 of the 26 attacks in round 2. Fixing those took one more pass, and round 3 then found new gaps.

### What the prototype adds

- Restricted services have named owners. It covers DataStoreService, MarketplaceService and InsertService.
- Services must be requested by a plain name, so the check can read it.
- Remote handlers may only be registered in one approved file.
- `loadstring`, `getfenv`, `require` by asset ID, missing `--!strict`, `any`, and old `wait()` calls are flagged.
- Scripts outside `src/`, or hidden in Roblox model files, are flagged.
- The copy of the check on `main` judges the pull request, so an agent can't edit its own judge.

### The cost: false alarms

On 25 pieces of legitimate code, the prototype wrongly flagged one: `IsDescendantOf(game)`. Today's check also wrongly flags one, a comment.

On 28,786 lines from two public Roblox libraries, [RbxUtil](https://github.com/Sleitnick/RbxUtil) and [ProfileStore](https://github.com/MadStudioRoblox/ProfileStore), it raised five clear false alarms on architecture rules. Four were harmless modules loaded through a variable, and one was the same `IsDescendantOf(game)` call. Another 19 were correct under the rules, but those files would need to be listed as owners. It also flagged 132 uses of `any`, so apply the type rules only to new code.

## Efficiency: where time and tokens go

The checks are already fast, so speeding them up saves almost nothing.

| What | Measured | Room to improve |
| --- | --- | --- |
| Today's check | 26 ms, of which 13 ms is Python starting | 2x at most, saving 0.01 s |
| Today's tests | 56 ms | Under 0.1 s in total |
| Prototype on 28,786 lines | 0.44 s | Not worth optimising |
| `AGENTS.md` | 1,713 characters, about 430 tokens | Under 0.5% of a 100,000-token task |
| CI on a pull request from this repo | Runs twice | 2x, by limiting `push` to `main` |

The real cost is likely to be rework: an agent gets something wrong, CI or you notice later, and it tries again. Three changes target that:

1. **Run the check locally before the agent finishes.** A mistake then costs milliseconds to find, not a CI run.
2. **Give the file, line and fix in every message.** The prototype does this.
3. **Shorten `AGENTS.md` as rules become checks.** [One study](https://arxiv.org/abs/2602.11988) found that such files raised agent cost by over 20% on average without generally improving success. It still found them useful for unusual coding practices.

How much rework these remove is unknown until it is measured.

## The limits: what can and can't be proven

### "50x is the maximum protection" is false

The ratio depends on the test list. The prototype missed 2 of 87 known attacks, which is 40x fewer than today. Fix those two and it misses none, so the ratio becomes infinite. Yet it would still miss most of round 3.

A multiple with no upper limit has no maximum to prove. It also says little about attacks nobody has tried.

### Perfect protection from reading code is impossible

This passes the prototype:

```lua
local k = script:GetAttribute("k")
local d = script.Parent.Parent.Parent[k]
```

The service name is stored in Studio, not in the code, so no code checker can know what it is. A checker must either miss cases like this or ban every lookup by variable, which would block normal code. This is a general limit on program analysis, known as Rice's theorem.

### Two real ceilings

**Rule coverage: 13x.** `AGENTS.md` has 13 rules, and one has its own check today. The most you can reach is 13 of 13. The prototype partly covers five, and some rules, such as using clear names, need human judgement.

**Total speed: set by how much of the time is rework.** If guardrails removed all rework at no cost, the best possible speed-up would be 1 ÷ (1 − rework share). This is Amdahl's law.

![Line chart of the best possible speed-up by share of time that is rework: 50 percent gives 2x, 80 gives 5x, 90 gives 10x, 95 gives 20x and 98 gives 50x.](images/speed-limit.svg)

*The curve only reaches 50x when 98% of the time is rework. This is a calculation, not a measurement.*

| Share of task time that is rework | Best possible speed-up |
| --- | --- |
| 50% | 2x |
| 80% | 5x |
| 90% | 10x |
| 95% | 20x |
| 98% | 50x |

### What would count as evidence for 50x

Today's check missed 74 of the 77 code attacks in rounds 1 and 2. To show a 50x lower miss rate with 95% confidence, a new check would need about 155 independent violations from real agent work, with none missed. The attacks here were written by the prototype's author, so they don't count as independent.

## What to build, in order

1. **Protect the judge.** Run the check from `main`, require your review on guardrail files, and give the agent its own GitHub account. Without this, a pull request can still edit the CI workflow and skip the check.
2. **Adopt the stronger check.** Start with the service, remote and runtime-code rules. Allow `IsDescendantOf(game)` and list your module loader as an exception.
3. **Leave types and lint to existing tools.** luau-lsp and Selene understand Luau properly. Both known attacks still missed, `{ any }` and an alias of `wait`, are in their area.
4. **Run it locally** at the end of every agent task.
5. **Try Roblox's own sandbox for DataStores.** [Script capabilities](https://create.roblox.com/docs/scripting/capabilities) can block DataStore calls while the game runs, however the name was built. The feature is experimental, so test it in a separate place first.
6. **Measure.** Run the same tasks with no rules, with `AGENTS.md` only, and with `AGENTS.md` plus checks. Record tokens, time, rework rounds and your interventions. Your benchmark README already describes this experiment.

The 40x result measures steps 1 and 2 only. Step 6 is the only way to get a true efficiency number.

## How this was tested

The repo at commit `760254d` was compared with the prototype in a separate copy. Nothing on GitHub was changed. Except for deliberate non-code files, every attack was checked for valid syntax with a Luau parser.

- The attacks and the prototype have the same author, so real results will differ.
- The guardrail-tampering result assumes CI runs the check from `main`.
- The token count is an estimate of four characters per token.
- Nothing was run inside Roblox Studio, no live agent tasks were measured, and the sandbox feature was not tested.
