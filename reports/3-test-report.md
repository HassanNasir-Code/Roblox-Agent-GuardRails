# Roblox Agent GuardRails: test report

29 December 2026 · [All reports](README.md)

> This report covers the change in [pull request #3](https://github.com/HassanNasir-Code/Roblox-Agent-GuardRails/pull/3). "Today's check" means `main` at commit `760254d`.

## Verdict: ready for review, with known gaps

The new check passed every test it was expected to pass. It is open as [pull request #3](https://github.com/HassanNasir-Code/Roblox-Agent-GuardRails/pull/3) and has not been merged. Testing can't guarantee that no unknown gaps are left.

- **It is much stronger than today's check.** Of 124 hand-written attacks, 8 get past it, and all 8 use one known trick.
- **New gaps kept turning up during testing.** Every one found was fixed or is listed below, but that pattern means others may exist.
- **One gap can only be closed in GitHub's settings.** A pull request can still rewrite the CI workflow and skip the check.

![Bar chart of attacks missed out of 124: the original check missed 113, the prototype 24, and pull request 3 misses 8.](images/attacks-missed.svg)

*Attacks that got through, by version. Lower is better.*

![A pull request starts two jobs. The verify job checks every script with the copy of the check on main, then runs the tests. The guardrail-files job compares the guardrail files. Clean changes go to you for review and merging. A broken rule or a changed guardrail file gives a red check.](images/new-check.svg)

*How a pull request is judged once #3 is merged. Until `main` is protected, a red check is only a warning.*

## Results

All numbers come from the final, frozen version.

| Test | Cases | Result |
| --- | --- | --- |
| Hand-written attacks, four rounds | 124 | 8 get through, all known |
| Random disguised programs that really reach DataStoreService | 500,000 | 98.1% caught; every miss is the same known trick |
| Random legitimate programs | 100,000 | No false alarms |
| Hand-written legitimate code, including 8 realistic game scripts | 63 | 1 false alarm |
| Random garbage input | 709,235 | No crashes |
| Hostile files of about 1 MB or more | 16 | All finish in about 1 second or less |
| Reading Luau the way the official parser does | 2,663 files | No text or code missed |
| Simulated pull requests, including 4 known gaps | 38 | All behave as predicted |
| Deliberately breaking the checker | 488 | Its own tests noticed 454 |
| The repo's own test suite, on Python 3.11, 3.12 and 3.13 | 28 tests | All pass |

The random programs were run in the official Luau engine, which decided whether each one really reached DataStoreService.

The 34 breakages that went unnoticed mostly change message wording, internal padding, or code that isn't valid Luau.

### On real Roblox code

The check read 343,841 lines from five open-source projects in about 3 seconds. Outside the Nevermore framework, 58,996 lines produced 11 alarms on service lookups and module loading. They came from code that loads modules or services through a variable.

It also raised many alarms for `any` and a missing `--!strict`. Those are correct under your rules, but older code would need cleaning up first.

## Gaps found during testing and fixed

<img src="images/gap-map.svg" alt="Map of gaps. Closed: disguised service names, files the check skipped, quiet rule changes, a check an agent could edit, and huge files that stall CI. Still open: names built at run time, a workflow that can be rewritten, and approved files that are trusted." width="620">

*Every kind of gap found, and where it stands.*

**Ways past the check**

- `"\DataStoreService"`: Luau ignores that backslash, so it is the same name.
- A `[[ ]]` string that starts on a new line, and code hidden after nested backtick strings.
- `Game` and `Workspace` with a capital letter.
- Scripts placed in a folder called `__pycache__`.
- Rojo's `.jsonc` files, and script source stored inside a `.meta.json` file.
- Links that point outside the repo.

**Ways to change the rules quietly**

- A nested `AGENTS.md`, `CLAUDE.md`, `.luaurc` or Rojo project file.
- Submodules, and `.gitattributes` settings that re-encode files.

**Mistakes in the new version itself**

- It rejected `require(ServerScriptService.Module)`, which is everyday Roblox code.
- It rejected `local delay, wait = 0.5, task.wait`.
- Two kinds of large file slowed it down, one to over 3 minutes.
- Its tests would have failed as soon as you added a Rojo project file.

GitHub also now [blocks `pull_request_target` by default](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target) in public repos. That trigger would have stopped pull requests editing their own CI, so the workflow uses `pull_request` with a trusted copy from `main` instead.

## Known gaps that remain

### Serious

1. **Names built while the game runs.** `script.Parent.Parent[script.Name]` can reach any service, and the name never appears in the code. The same trick works on remote events.
2. **Rewriting or deleting the CI workflow.** A pull request that removes both checks shows nothing red. Only required checks and code owner review on GitHub stop this.
3. **Approved files are trusted.** Nothing checks whether `DataService` saves data safely, or whether `Remotes` really validates requests. The check only controls where that code lives.

![Before the merge, the check sees only parent[script.Name] and passes it. In the live game, the script reads its own name, DataStoreService, and reaches player data directly.](images/hidden-name.svg)

*Gap 1: the check never sees the name, because it only exists while the game runs.*

### Minor

- An asset ID stored in a table, as in `require(t.id)`, is not flagged.
- `pcall(wait, 1)` is not flagged.
- A variable named `any` causes a false alarm.
- Frameworks with their own `GetService`, such as Nevermore, cause many false alarms.
- Module loaders must be listed under `module_loaders` in `guardrails.json`.
- Downloaded Wally packages outside `src/` are flagged when you run the check on your own computer.

## Not tested

- Windows and macOS.
- Roblox Studio. This change adds no game code, so there is nothing to playtest yet.
- The new rules blocking a bad pull request on GitHub. Pull requests are judged by the check on `main`, which stays the old one until #3 is merged.

GitHub Actions did run on #3, and both jobs passed with all 28 tests. At that point `main` had no branch protection.

## Still to do

- [ ] Review and merge #3.
- [ ] Protect `main`: require a pull request, the `verify` check, and code owner review.
- [ ] Give the agent its own GitHub account. Authors can't approve their own pull requests.
- [ ] Open a test pull request that adds `game:GetService("DataStoreService")` to a new file in `src/`. `verify` should fail.
- [ ] Open a test pull request that edits `guardrails.json`. `guardrail-files` should fail.

After that, a red `guardrail-files` means the pull request changes the rules, so read it before approving. It will also be red when you change them on purpose.
