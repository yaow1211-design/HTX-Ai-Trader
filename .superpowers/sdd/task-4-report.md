# Task 4 Report

## Scope completed

- Rewired the default demo execution flow in `frontend/src/App.tsx` to prefer backend HTX paper execution via `runHtxPaperExecution(strategy, 30)`.
- Rewired proof generation in the same flow to prefer backend proof hashing via `generateBackendProof(strategy, backtest, executionLogs, "v1")`.
- Preserved local fallback behavior:
  - local execution logs remain available if `/api/trade/htx-paper` fails
  - local proof generation remains available if backend proof hashing fails
- Shifted default frontend market-data story toward HTX:
  - default exchange fallback changed from `binance` to `htx`
  - live market data source label changed from `hummingbot` to `htx_live`
- Updated user-visible execution copy to make HTX paper execution the primary demo story.

## Files changed

- `frontend/src/App.tsx`
- `frontend/src/components/OrdersTable.tsx`
- `frontend/src/lib/sample.ts`
- `frontend/src/lib/risk.ts`

## Behavior notes

- Main demo path now attempts backend HTX paper execution after strategy parsing and backtest generation.
- Main demo path now attempts backend proof generation using the final execution log set.
- Hummingbot UI/config remains present but optional; the main execution engine shown in the demo result is now `htx_paper`.
- Visible final-demo copy now includes:
  - `HTX paper execution`
  - `No real HTX order was sent`
  - `HTX market-data backed strategy workflow`

## Validation run

### Copy scan

- Searched for forbidden/demo copy regressions in `frontend/src`.
- Confirmed the required HTX phrases are present in user-visible frontend code.

### TypeScript check

Command:

```bash
cd frontend
npx tsc --noEmit
```

Result:

- Blocked by environment.
- `frontend/node_modules` is absent in this worktree.
- `npx` attempted network resolution for `tsc` and failed with:
  - `getaddrinfo ENOTFOUND registry.npmjs.org`

### Production build

Command:

```bash
cd frontend
npm run build
```

Result:

- Blocked by environment.
- Build script failed immediately because local `tsc` is unavailable without installed dependencies:
  - `sh: tsc: command not found`

## Commit

- Created commit:
  - `feat: use HTX paper execution in demo flow`

## Remaining concerns

- I could not complete the requested TypeScript/build verification offline because this worktree does not have frontend dependencies installed and network access to npm is unavailable.
- There is no `htx_cached` path surfaced by the frontend-only candle fetch call; the explicit `htx_live -> htx_cached -> local_sample` fallback remains a backend contract for HTX-backed routes, including the new `/api/trade/htx-paper` execution path.

## Review fix follow-up

- Switched rule-based and LLM controller defaults from `binance` to `htx`, and normalized final-demo controller exchanges in `App.tsx` so the final demo path no longer prefers a Binance-configured exchange.
- Moved local proof fallback generation to the backend-proof failure path so the fallback hash is recomputed from the final displayed execution logs, including successful HTX paper execution logs.
- Updated execution labels in `App.tsx` and `OrdersTable.tsx` so local fallback is shown as `local preview`, not `HTX paper execution`.
- Changed fallback status handling in `App.tsx` from a single overwritten string to an accumulated message list so execution and proof fallback notices are both preserved.
