# Roblox Agent Guardrails

A lightweight, reusable starter for AI-assisted Roblox development. Inspired by the idea of constrained APIs and deterministic verification, not an implementation of any proprietary framework.

## Adopt in an existing game

1. Merge AGENTS.md into your existing agent instructions; retain your vault and gameplay decisions.
2. Copy scripts/, tests/ and .github/workflows/ into your repository, merging existing CI rather than replacing it.
3. Configure guardrails.json to match your actual source roots and persistence service paths. The defaults assume src/ and a DataService module.
4. Run `python scripts/check.py` and `python -m unittest discover -s tests` from the repository root (Python 3.10+).
5. Add the CI check as a required status check using GitHub branch protection/rulesets where available. Protect guardrail files with appropriate review rules.

## What is enforced

The starter rejects new Luau source using direct literal DataStoreService access outside configured owners. This is a heuristic text check, not a parser or security boundary. It can flag strings/comments and miss aliases or dynamic access. Tests cover its basic behavior. Missing source roots fail explicitly.

## Next steps

Integrate Rojo, Selene, StyLua and Roblox-aware Luau analysis using your project's actual toolchain. Add runtime tests for remote validation, duplicate reward claims, persistence and resource cleanup. Centralize protected systems before adding ownership checks. Keep the vault separate from implementation rules. Do not ban all comments or Markdown blindly.

This starter does not contain a game, enforce all AGENTS.md rules, or verify Roblox runtime behavior. No third-party tools are installed by it.
