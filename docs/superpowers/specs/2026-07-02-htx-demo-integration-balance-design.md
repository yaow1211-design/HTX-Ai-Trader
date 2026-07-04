# HTX Demo Integration Balance Design

## Decision

Adopt the balanced demo strategy:

- P0 demo mainline: HTX API market data plus HTX paper execution.
- P1 optional validation: Hummingbot account configuration, HTX/Huobi connector probe, and future paper-trade validation.
- Team contribution framing: each member's work remains visible, but only stable HTX paper execution carries the final live demo.

This keeps the hackathon story HTX-native while respecting the Hummingbot and frontend work already contributed by teammates.

## Context

The branch `codex/htx-api-paper-execution` already completed the HTX paper execution line:

- `/api/trade/htx-paper` uses HTX market data and produces HTX paper execution logs.
- `/api/demo/run` uses `run_htx_paper_execution(...)` for execution logs and proof hashing.
- The frontend demo flow calls HTX paper execution and keeps proof hash linkage.
- Hummingbot remains available for HTX/Huobi connector probing and optional validation.
- Safety copy is standardized as `No real HTX order was sent`.
- Public docs now describe HTX paper execution as the MVP execution path.

Recent teammate updates should be preserved in the final story:

- `linqining`: frontend refactor, Hummingbot integration, Hummingbot user account configuration.
- `chesley666`: dotenv/env configuration, HTX timeframe support, fine-grained backtest work, frontend stack documentation.
- `Wang Mia`: HTX snapshot caching, cached metadata display, product and demo coordination.
- `yaow1211-design`: HTX paper execution service/API, frontend integration, demo route correction, proof linkage, QA checklist.

## Product Narrative

ProfitPrince is an HTX-native AI strategy workflow:

1. A user describes a trading idea in natural language.
2. The system turns it into structured strategy JSON.
3. The system uses HTX-compatible market data for backtesting.
4. AI explains risk and optimization direction.
5. HTX paper execution creates paper orders, fills, exits, and logs.
6. The UI displays `No real HTX order was sent`.
7. Strategy, backtest, and execution logs produce verifiable hashes.

Hummingbot is presented as an optional advanced integration layer:

1. User configures Hummingbot account settings.
2. The system probes HTX/Huobi connector availability.
3. If available, future iterations can use Hummingbot for paper-trade validation.
4. The final hackathon demo does not depend on a live Hummingbot service.

## Demo Flow

The final live demo should use only this P0 path:

```text
Natural language strategy
-> Strategy JSON
-> HTX market data
-> Backtest
-> Risk explanation
-> HTX paper execution
-> "No real HTX order was sent"
-> Proof hash
```

The Hummingbot panel may be shown after the main demo as optional validation:

```text
Advanced Integration: Hummingbot Optional Validation
-> account config
-> HTX/Huobi connector probe
-> future bot validation path
```

## Contribution Framing

| Member | Contribution | Final Placement |
| --- | --- | --- |
| linqining | Hummingbot integration, frontend refactor, user account configuration | Advanced Integration / Optional Validation |
| chesley666 | dotenv/env config, HTX timeframes, sub-candle backtest, docs stack correction | Engineering stability and backtest credibility |
| Wang Mia | HTX snapshot cache, metadata display, PM/product coordination | Data reliability and demo stability |
| yaow1211-design | HTX paper execution, API route, frontend flow, proof linkage, QA | Final P0 demo mainline |

## Risk Boundaries

- No real HTX order was sent.
- No exchange API keys are stored in the frontend.
- No profit, risk-free, or guaranteed-return claim is made.
- Hummingbot availability must not block the final demo.
- If Hummingbot is unavailable, the demo still succeeds through HTX paper execution.

## Acceptance Criteria

- The main demo can complete without Hummingbot running.
- The UI can show `No real HTX order was sent` in execution logs or the order panel.
- `/api/demo/run` and the frontend demo flow use HTX paper execution for execution logs.
- Hummingbot is described as optional validation, not the MVP execution dependency.
- Public docs and team-facing notes credit Hummingbot work without making it the primary demo path.
