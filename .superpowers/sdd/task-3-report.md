# Task 3 Report: Frontend HTX Paper API Client

## Outcome

Added a frontend backend client for HTX paper execution and shared proof generation types.

## What changed

- Added `HtxPaperExecutionResult` and `BackendProofRecord` to `frontend/src/types.ts`.
- Created `frontend/src/api/backend.ts` with:
  - `runHtxPaperExecution(strategy, limit?)`
  - `generateBackendProof(strategy, backtest, executionLogs, version?)`
- The client posts to:
  - `POST /api/trade/htx-paper`
  - `POST /api/proof/hash`
- The request helper reads the backend response body once, parses JSON when possible, and falls back to a plain-text error message when the payload is not JSON.

## Verification

- `git diff --check -- frontend/src/types.ts frontend/src/api/backend.ts`

## Concerns

- `cd frontend && npx tsc --noEmit` could not complete in this sandbox because `npx` attempted to reach `registry.npmjs.org`, which is blocked here.
- The workspace does not currently have a local `frontend/node_modules/.bin/tsc`, so I could not run an offline TypeScript check.

## Fix Report

- Removed the duplicate `BackendProofRecord` export and now return `ProofRecord` from `generateBackendProof` so the frontend keeps one proof contract.
- Updated `postJson` to surface plain-text response bodies from failed backend calls before falling back to `HTTP <status>`.
