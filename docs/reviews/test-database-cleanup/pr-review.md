Reviewed at `55a0b4996900`.

**Verdict:** ready — the new cleanup does what it says for both kinds of role the suite runs as; one low finding asks for a sentence in the handoff.

**Decisions:**
- The cleanup ends only its own role's connections and leaves any other session to the plain drop: recorded, the comment at `api/tests/conftest.py:94`.
- The fix ships without a regression test: silent (finding 1).

**Measured:** `api/tests/conftest.py` +11 / -2, the handoff +11; no estimate stated. The Postgres suite 31 s and 493 passed by the PR body, "as before"; not re-run, as the brief asks. In a throwaway Postgres 17 with a worker in the database and a stray connection open, for a role without superuser: the old statement failed 1 of 2 with "permission denied to terminate process", the new ones passed 2 of 2 in at most 0.13 s.

### 1. direction · low · `docs/handoffs/2026-12-23-test-database-cleanup.md:7` — the fix has no test that fails before it, and neither the handoff nor the PR says why
Proof: `api/tests/CLAUDE.md:67` asks one of "every fixed defect". CI cannot stand in: its role is the server's superuser (`.github/workflows/api.yml:36`), and as a superuser the old statement passed 2 of 2 in the same probe. So "in none of CI's" is no evidence about how often it happens.
Fix: one sentence in the handoff: no test, because it needs an autovacuum worker held in a real Postgres, and CI's superuser role never meets the error. Prose, because such a test would be slow and chancy (the old statement passed once in two here), and a script check would guard a single statement.
