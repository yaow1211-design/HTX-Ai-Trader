# HTX Demo Integration Balance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Lock the final demo strategy to HTX paper execution while preserving Hummingbot as optional validation and crediting teammate contributions.

**Architecture:** No new runtime subsystem is required. The current branch already routes the P0 demo through HTX paper execution; this plan adds the approved decision record and verifies that docs, tests, and git state support the balanced narrative.

**Tech Stack:** Python FastAPI backend, React 18 + TypeScript + Vite frontend, Markdown docs, git/GitHub.

## Global Constraints

- P0 demo mainline must be HTX API market data plus HTX paper execution.
- Hummingbot must be optional validation and must not block final demo success.
- Exact visible safety phrase: `No real HTX order was sent`.
- No real HTX order placement, no frontend exchange secrets, no guaranteed-return claims.
- Teammate Hummingbot, frontend, config, backtest, and HTX cache work must be credited without changing the P0 execution dependency.

---

### Task 1: Record Balanced Demo Decision

**Files:**
- Create: `docs/superpowers/specs/2026-07-02-htx-demo-integration-balance-design.md`
- Create: `docs/superpowers/plans/2026-07-02-htx-demo-integration-balance.md`

**Interfaces:**
- Consumes: existing HTX paper execution branch behavior and teammate update context.
- Produces: decision record used for final demo/PPT/team communication.

- [ ] **Step 1: Add design record**

Create `docs/superpowers/specs/2026-07-02-htx-demo-integration-balance-design.md` with the approved Scheme 3 decision:

```markdown
# HTX Demo Integration Balance Design

Decision: P0 demo mainline is HTX API market data plus HTX paper execution. Hummingbot is P1 optional validation. Team contributions remain visible in the final narrative.
```

- [ ] **Step 2: Add implementation plan**

Create this plan file so future agents understand that implementation is primarily decision-record and verification work.

- [ ] **Step 3: Verify branch state**

Run:

```bash
git status --short --branch
```

Expected: branch is `codex/htx-api-paper-execution`; only these two new docs are uncommitted before commit.

- [ ] **Step 4: Commit docs**

Run:

```bash
git add docs/superpowers/specs/2026-07-02-htx-demo-integration-balance-design.md docs/superpowers/plans/2026-07-02-htx-demo-integration-balance.md
git commit -m "docs: record HTX demo integration balance"
```

Expected: commit succeeds.

### Task 2: Verify Existing Implementation Matches Decision

**Files:**
- Read: `backend/app/services/demo_runner.py`
- Read: `frontend/src/App.tsx`
- Read: `frontend/src/components/OrdersTable.tsx`
- Read: `README.md`
- Read: `docs/htx-integration.md`

**Interfaces:**
- Consumes: committed branch code.
- Produces: verification evidence for push/PR.

- [ ] **Step 1: Run backend tests**

Run:

```bash
cd backend
python3 -m pytest -v
```

Expected: all tests pass; current known good result is `38 passed`.

- [ ] **Step 2: Run frontend checks**

Run:

```bash
cd frontend
npx tsc --noEmit
npm run build
```

Expected: both commands pass.

- [ ] **Step 3: Verify key copy and dependency boundaries**

Run:

```bash
rg -n "No real HTX order was sent|HTX paper execution|Hummingbot|optional" README.md docs backend/app frontend/src
```

Expected:

- Safety phrase appears in backend execution logs and frontend order UI.
- HTX paper execution appears as MVP/P0 execution path.
- Hummingbot appears as optional integration or validation, not the final demo dependency.

- [ ] **Step 4: Verify no internal artifacts are tracked**

Run:

```bash
git ls-files .superpowers
```

Expected: no output.

### Task 3: Push Branch

**Files:**
- No file edits.

**Interfaces:**
- Consumes: verified branch `codex/htx-api-paper-execution`.
- Produces: pushed GitHub branch ready for PR.

- [ ] **Step 1: Attempt to fetch remote main**

Run:

```bash
git fetch origin main
```

Expected: succeeds if GitHub network is available. If it fails with SSL/network error, record the blocker and continue to push the feature branch.

- [ ] **Step 2: Push feature branch**

Run:

```bash
git push -u origin codex/htx-api-paper-execution
```

Expected: branch is available on GitHub. If authentication or network fails, report the exact error.

- [ ] **Step 3: Create PR if tooling is authenticated**

Run:

```bash
gh pr create --base main --head codex/htx-api-paper-execution --title "HTX paper execution demo mainline" --body "Makes HTX API + HTX paper execution the final demo mainline while preserving Hummingbot as optional validation."
```

Expected: PR URL is returned. If `gh` is missing or unauthenticated, provide the GitHub compare URL for manual PR creation.

## Self-Review

**Spec coverage:** The plan covers decision recording, verification, and push/PR attempt.

**Placeholder scan:** No placeholder markers remain.

**Type consistency:** No code types are introduced by this plan.
