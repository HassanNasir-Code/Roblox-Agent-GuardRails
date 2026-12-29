# Roblox Agent GuardRails: what to improve

29 December 2026 · [All reports](README.md)

> "Today" in this report means `main` at commit `760254d`. Problems 1 to 3 are addressed in [pull request #3](https://github.com/HassanNasir-Code/Roblox-Agent-GuardRails/pull/3). Protecting `main` is still to do.

## Summary

The rules are well written, but almost nothing enforces them yet. `AGENTS.md` has 13 rules and one automated check, for DataStoreService. That check can be skipped by writing the call differently, or switched off by the agent it is meant to stop.

Three fixes matter most:

1. **Protect the checker.** An agent can edit the config or the script, and CI still passes.
2. **Fix the matching.** Seven other ways of writing the same call got past it. A change of about 15 lines catches six of them and clears all four known benchmark gaps.
3. **Add the standard Luau tools.** StyLua, Selene and luau-lsp would cover formatting, lint and types, which are only written advice today.

## What works today

- **`AGENTS.md` is short and specific.** Claude Code 2.1.277 and later [reads it directly](https://code.claude.com/docs/en/memory) when a project has no `CLAUDE.md`, so no extra file is needed.
- **The benchmark is honest.** It records four known gaps, and its README warns against claiming token savings without data.
- **The tests catch some tampering.** Narrowing the check to files named "Quest" made them fail.
- **CI has read-only permissions**, and the checker needs no installed packages.

## Problems, most important first

### 1. An agent can switch the guardrail off

A file with a direct DataStoreService call was added to a copy of the repo, then the guardrail was weakened in three ways. Each time, both the check and all five tests passed:

- Adding the offending file to `datastore_owners` in `guardrails.json`
- Setting `source_roots` to an empty list
- Making `main()` in `scripts/check.py` always return 0

![An agent adds a bad file, adds itself to guardrails.json as an allowed owner, and opens a pull request. The check reads the edited rules, passes, and the bad code reaches main.](images/old-check.svg)

*How an agent could switch off the check: the pull request was judged by its own edited copy of the rules.*

`AGENTS.md` says guardrail changes need approval, but nothing in the repo enforces it. Claude Code's documentation says such files are [context, not enforced configuration](https://code.claude.com/docs/en/memory).

**Fix:** add `.github/CODEOWNERS` covering `/.github/`, `/scripts/`, `/tests/`, `/benchmarks/`, `/guardrails.json` and `/AGENTS.md`. Then protect `main` so it requires a pull request, a passing check and [code owner review](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners).

The agent also needs its own GitHub account, without admin rights. [Authors can't approve their own pull requests](https://docs.github.com/en/pull-requests/how-tos/review-pull-requests/approving-a-pull-request-with-required-reviews), so if it uses yours, you can't approve its work.

### 2. The DataStoreService check is easy to get past

The pattern in `scripts/check.py` only recognises `GetService("DataStoreService")` with brackets and plain quotes. It also flags comments and strings that merely mention the call.

| How the call is written | Today | With the fix |
| --- | --- | --- |
| `game:GetService("DataStoreService")` | Caught | Caught |
| `game:GetService"DataStoreService"` | Missed | Caught |
| `game:GetService([[DataStoreService]])` | Missed | Caught |
| Backtick string | Missed | Caught |
| Comment placed inside the brackets | Missed | Caught |
| `game:FindService("DataStoreService")` | Missed | Caught |
| `game["DataStoreService"]` | Missed | Caught |
| `"DataStore".."Service"` | Missed | Missed |

**Fix:** read the source as tokens, and flag any whole string or `.field` that equals `DataStoreService`. This version scored 9 out of 9 on the benchmark, up from 5, and passed the existing tests:

```python
TOKEN = re.compile(r'''
    --\[(?P<c>=*)\[.*?\](?P=c)\] | --[^\n]*
  | \[(?P<l>=*)\[(?P<long>.*?)\](?P=l)\]
  | (?P<q>["'`])(?P<short>(?:\\.|(?!(?P=q)).)*)(?P=q)
  | \.\s*(?P<field>DataStoreService)\b
''', re.S | re.X)

def violations(path, source, owners):
    if path in owners:
        return []
    return [
        f"ARCH001 {path}:{source.count(chr(10), 0, m.start()) + 1}: direct DataStoreService access can lose player data; call {' or '.join(owners) or 'the approved persistence service'} instead."
        for m in TOKEN.finditer(source)
        if 'DataStoreService' in (m['long'], m['short'], m['field'])
    ]
```

The trade-off is that it also flags a harmless string that is exactly `"DataStoreService"`, such as one in a list of service names. Names built at runtime need a real Luau parser.

### 3. The check can pass without checking anything

- `src/` is empty, so today's "Guardrail checks passed" covers zero files.
- The approved owner, `src/server/Services/DataService.luau`, does not exist, and the check does not say so.
- Only `.lua` and `.luau` files under `src/` are read. Scripts elsewhere, or inside `.rbxmx` model files, are skipped.
- No test runs `main()`, which is why forcing it to return 0 goes unnoticed.
- A file that isn't UTF-8, or a missing config key, crashes with a Python traceback instead of a clear message.

**Fix:** print the number of files checked, fail on an empty `source_roots`, and add one test that runs `main()` on a folder containing a violation.

### 4. Lint, formatting and types are not checked

`AGENTS.md` asks for strict Luau, no `any`, and lint "where configured". Nothing is configured: there is no `selene.toml`, `stylua.toml`, `.luaurc`, Rojo project or tool version file.

**Fix:** pin the tools with Rokit and run StyLua, Selene and `luau-lsp analyze` in CI. [dinoderek/rob](https://github.com/dinoderek/rob) is a useful example: one command runs formatting, lint, types, unit tests and a Rojo build without Roblox credentials.

### 5. Agents have nothing to copy

`AGENTS.md` tells agents to follow "existing approved interfaces" and the vault. There are no interfaces, and the vault holds only a one-line README. An agent has to invent both, which the rules forbid.

**Fix:** add one small working example: a `DataService`, a currency service that uses it, one validated and rate-limited remote, and a vault entry describing the mechanic.

### 6. It isn't ready to reuse in other projects

- **No licence.** Under [default copyright law](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository), nobody else may copy or adapt the code. MIT is a common choice if you want people to use it.
- **No setup steps.** The README explains why the project exists, but not how to add it to a game or run it.
- **The README reads as if more is enforced than is.** Its "Actionable Error Messages" section promises what, why and what to do instead. The real message gives no line number, reason or service path.

**Fix:** add a licence, a short quick start, and a table showing which rules are enforced and which are advice.

### 7. Smaller issues

- `test_benchmark.py` expects exactly 9 cases, so adding a case breaks the test.
- The same test uses `<=` for known gaps, so a fixed gap can stay on the list unnoticed. Use `==`.
- CI runs twice on pull requests from branches in this repo. Limit `push` to `main`.
- Actions use version tags, which can be moved. GitHub recommends a workflow lockfile or [pinning to a full commit SHA](https://docs.github.com/en/actions/reference/security/secure-use).

## Recommended order of work

- [ ] Add CODEOWNERS, protect `main`, and give the agent its own account
- [ ] Swap in the new matching code and add the missed forms as benchmark cases
- [ ] Make the check report its file count, and test `main()`
- [ ] Add a licence and a quick start
- [ ] Add StyLua, Selene and luau-lsp to CI
- [ ] Build the example `DataService` and currency service
- [ ] Add the next automated rule only after an agent repeats a real mistake

For that next rule, MarketplaceService is a natural candidate, because `AGENTS.md` already says purchases belong to one service. Changing `datastore_owners` to a map of service to owners would let the same code cover both.

## How this was checked

Every file at commit `760254d` was read. The tests, checker and benchmark were run, and the bypasses and the fix were tried in a separate copy. Nothing in the GitHub repo was changed.

Not checked: past CI runs and behaviour inside Roblox Studio.

**Update:** GitHub was checked later the same day, and `main` had no branch protection.
