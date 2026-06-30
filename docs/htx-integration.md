# HTX Integration

## Current MVP Integration

ProfitPrince is HTX-native at the workflow and market-data layer.

Implemented:

- HTX-compatible K-line adapter.
- BTC/USDT and ETH/USDT strategy symbols.
- HTX market data source label.
- Last-successful HTX snapshot fallback for demo stability.
- Bundled local sample fallback when no live or cached data exists.
- HTX paper execution workflow.

## HTX Paper Execution Boundary

The final hackathon demo uses HTX public market data as the primary data source and runs a paper execution workflow from the same HTX-backed strategy state.

P0 behavior:

- Fetch BTC/USDT and ETH/USDT K-lines from HTX-compatible public market APIs.
- Fall back from `htx_live` to `htx_cached` to `local_sample` when external APIs are unavailable.
- Generate HTX paper execution logs from strategy rules and HTX-backed candles.
- Display explicit safety copy: “No real HTX order was sent.”
- Hash strategy, backtest result, and paper execution logs into a verifiable record.

P0 does not:

- Place live HTX orders.
- Store exchange API keys in frontend code.
- Custody user funds.
- Promise returns.

P1 can validate Hummingbot’s HTX/Huobi connector for paper trade. If that connector is unstable, the P0 HTX paper execution adapter remains the final demo path.

## Market Data Adapter

Backend service:

```text
backend/app/services/htx_market.py
```

Behavior:

1. Convert `BTC/USDT` into HTX-compatible symbol format such as `btcusdt`.
2. Convert timeframe into HTX-compatible periods such as `60min`.
3. Request K-line data from HTX/Huobi-compatible endpoints.
4. Normalize response fields into the shared `Kline` model.
5. Persist each successful live response into `backend/app/data/cache/` as the latest valid HTX-compatible snapshot.
6. If the live endpoint is unavailable, fall back to the latest cached snapshot.
7. If no cached snapshot exists, fall back to bundled local sample data in `backend/app/data/sample_klines/`.

Cached snapshot metadata:

- `fetchedAt`
- `endpoint`
- `symbol`
- `timeframe`
- `count`

Data source labels:

- `htx_live`
- `htx_cached`
- `local_sample`
- `local_sample_preview`

The cache directory is runtime state and is intentionally gitignored. The committed `sample_klines/` files remain stable demo fixtures and are not overwritten by live market pulls.

When the API returns `source: "htx_cached"`, the frontend displays the cached data age as `Last HTX snapshot: YYYY-MM-DD HH:mm UTC`.

## HTX Paper Execution Boundary

The MVP HTX paper execution flow remains safety-bounded:

- Order created.
- Order filled.
- Take-profit triggered.
- Stop-loss triggered.
- Manual stop.

No real HTX order was sent in the MVP. This is a deliberate safety boundary for hackathon demonstration and compliance.

## Future HTX API Extension

P1 can add:

- Read-only account import.
- Imported historical trade analysis.
- Paper-trading account abstraction.
- Optional live HTX order placement only after explicit user authorization.

Suggested progression:

1. Keep current HTX paper execution flow as the default demo path.
2. Add read-only HTX account import.
3. Validate Hummingbot's HTX/Huobi connector for paper trade.
4. Add real order placement only behind a separate permission and risk gate.

## HTX Ecosystem Fit

ProfitPrince can support:

- Strategy research for HTX users.
- HTX pair-specific backtesting.
- Risk-aware HTX paper execution.
- Verifiable strategy record history.
- Future strategy marketplace tied to creator reputation.

## Submission Wording

Use:

- "HTX market-data backed strategy workflow."
- "HTX API-backed paper execution in MVP."
- "Ready for HTX trading API integration."
- "No custody and no real order placement in MVP."

Avoid:

- "Live auto-trading."
- "Guaranteed HTX profit."
- "Risk-free strategy."
- "Real exchange execution" unless a real execution integration is added.
