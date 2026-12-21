# Agent engineering contract

The vault defines gameplay intent. Existing approved interfaces define implementation patterns. Automated checks define enforceable constraints.

- Inspect relevant code and vault entries before editing. Do not invent mechanics.
- Make the smallest complete change. Avoid duplicate systems, speculative abstractions, dead code, placeholders and silent failures.
- Use strict Luau for new modules; avoid `any` and error suppression.
- Keep gameplay state server-authoritative. Validate and rate-limit remote requests; never trust client rewards, damage or ownership claims.
- Centralize currency, inventory, combat, persistence, purchases and rewards behind owning services. Do not bypass their interfaces.
- Prefer event-driven logic; bound loops and tasks; clean up connections and instances. Do not hide races with arbitrary delays.
- Use clear names and types. Comments should explain non-obvious invariants, security or engine limitations, not restate code.
- Do not create unsolicited Markdown. Update the vault only for durable approved decisions.
- Run formatting, lint, type checks and relevant tests where configured. Run `python scripts/check.py` and `python -m unittest discover -s tests`.
- Inspect the final diff. Report checks actually run, results and unverified runtime behavior.
- Never weaken tests, checks, validation or CI to pass a task. Guardrail changes require approval.
- Convert recurring mistakes into actionable deterministic checks or regression tests; prefer architecture that makes mistakes impossible.
- Escalate conflicting requirements, security-sensitive design changes and ambiguous gameplay decisions. Otherwise fix check failures independently.
