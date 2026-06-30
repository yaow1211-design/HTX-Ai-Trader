# HTX API Paper Execution Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make HTX API the primary demo path by using HTX market data for backtesting and HTX-driven paper execution logs for the final hackathon demo, while keeping real-money trading and complex chain proof out of P0.

**Architecture:** Keep the existing HTX market-data adapter as the canonical source of candles. Add a focused `htx_paper_execution` service that converts a validated `Strategy` plus HTX K-lines into a paper order lifecycle, then expose it through a dedicated API route and feed the existing proof hash service with the resulting execution logs. Hummingbot remains an optional P1 execution path only if its HTX/Huobi connector is verified.

**Tech Stack:** Python 3.9+, FastAPI, pytest, React 18, TypeScript, Vite, HTX/Huobi public spot market API, existing SHA-256 proof hasher.

## Global Constraints

- Final demo must use HTX API as the main data source and product story.
- MVP must not place real HTX orders, custody funds, or promise returns.
- HTX API keys must never be committed, pasted into frontend code, or sent to the browser.
- P0 execution is paper execution driven by HTX market data.
- Hummingbot HTX/Huobi connector is P1 if it can be verified quickly; the legacy exchange mainline must not appear in final demo or pitch as the main execution layer.
- Complex ZK proof, VM proof, testnet anchoring, and real HTX trading API order placement are roadmap items.
- Preserve existing fallback order for market data: `htx_live -> htx_cached -> local_sample`.
- Local repository note: `/Users/wangmia/HTX-Ai-Trader-readme` was observed at commit `9a9b209`, behind GitHub `main`; implementation should first update to the latest `Build-Profit/HTX-Ai-Trader` main branch or use a fresh clone.

---

## File Structure

Implementation targets the `Build-Profit/HTX-Ai-Trader` repository.

- `backend/app/services/htx_market.py`  
  Existing HTX public market adapter. Reuse `get_klines()`, `get_klines_with_fine()`, and `make_fine_fetch_callback()` instead of creating a second market client.

- `backend/app/services/htx_paper_execution.py`  
  New focused service. Owns HTX-driven paper execution. It consumes `Strategy`, HTX `Kline` arrays, optional fine candles, and returns execution logs plus metadata.

- `backend/app/api/trade.py`  
  Existing trade API. Add a new `POST /api/trade/htx-paper` route without changing the current `/api/trade/simulate` route.

- `backend/tests/test_htx_paper_execution.py`  
  New unit tests for paper execution semantics: source labeling, no real-order wording, take-profit, stop-loss, manual close, and fine-candle resolution.

- `backend/tests/test_api_routes.py`  
  Extend existing API route tests to cover `/api/trade/htx-paper`.

- `frontend/src/types.ts`  
  Add optional execution metadata fields if missing: `engine`, `source`, `dataSource`, and `paperMode`.

- `frontend/src/api/backend.ts`  
  New small frontend API client for backend-owned routes if no such file exists. It should call `/api/trade/htx-paper` and `/api/proof/hash`.

- `frontend/src/App.tsx`  
  Wire the demo action so HTX paper execution is the default execution step after strategy/backtest/risk. Keep the Hummingbot panel visible as an optional integration panel, not the required path.

- `docs/pitch/demo-script.md`  
  Update final demo script to say “HTX API + HTX paper execution” instead of the legacy exchange path or generic simulated execution.

- `docs/htx-integration.md`  
  Update integration doc with P0/P1/P2 boundaries.

---

### Task 1: Add HTX Paper Execution Service

**Files:**
- Create: `backend/app/services/htx_paper_execution.py`
- Test: `backend/tests/test_htx_paper_execution.py`

**Interfaces:**
- Consumes: `Strategy` from `app.models.strategy`, `Kline` from `app.models.market`, `ExecutionLog` from `app.models.trade`
- Produces: `run_htx_paper_execution(strategy: Strategy, klines: list[Kline], fine_klines_map: dict[str, list[Kline]] | None = None, data_source: str = "htx_live") -> dict`
- Return shape:

```python
{
    "engine": "htx_paper",
    "source": "htx_live",
    "paperMode": True,
    "executionLogs": [log.to_dict(), ...],
}
```

- [ ] **Step 1: Write failing unit tests for take-profit and no-real-order semantics**

Create `backend/tests/test_htx_paper_execution.py`:

```python
from app.models.market import Kline
from app.models.strategy import EntryRule, ExitRule, RiskRule, Strategy
from app.services.htx_paper_execution import run_htx_paper_execution


def _strategy() -> Strategy:
    return Strategy(
        symbol="BTC/USDT",
        timeframe="1h",
        capital=1000,
        entry=EntryRule(type="price_drop", drop_percent=5),
        exit=ExitRule(take_profit_percent=10, stop_loss_percent=3),
        risk=RiskRule(max_drawdown_percent=5, position_size_percent=30, risk_level="medium"),
    )


def _kline(ts: str, open_: float, high: float, low: float, close: float) -> Kline:
    return Kline(timestamp=ts, open=open_, high=high, low=low, close=close, volume=10)


def test_htx_paper_execution_take_profit_uses_htx_source_and_never_claims_real_order():
    result = run_htx_paper_execution(
        _strategy(),
        [
            _kline("1", 100, 101, 99, 100),
            _kline("2", 100, 112, 99, 111),
        ],
        data_source="htx_live",
    )

    assert result["engine"] == "htx_paper"
    assert result["source"] == "htx_live"
    assert result["paperMode"] is True
    assert [log["event"] for log in result["executionLogs"]] == [
        "paper_order_created",
        "paper_order_filled",
        "paper_take_profit_triggered",
    ]
    assert all("No real HTX order was sent" in log["message"] for log in result["executionLogs"])
    assert result["executionLogs"][0]["symbol"] == "BTC/USDT"
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
cd backend
python3 -m pytest tests/test_htx_paper_execution.py::test_htx_paper_execution_take_profit_uses_htx_source_and_never_claims_real_order -v
```

Expected: FAIL with `ModuleNotFoundError: No module named 'app.services.htx_paper_execution'`.

- [ ] **Step 3: Implement minimal HTX paper execution service**

Create `backend/app/services/htx_paper_execution.py`:

```python
from typing import Dict, List, Optional

from app.models.market import Kline
from app.models.strategy import Strategy
from app.models.trade import ExecutionLog


def run_htx_paper_execution(
    strategy: Strategy,
    klines: List[Kline],
    fine_klines_map: Optional[Dict[str, List[Kline]]] = None,
    data_source: str = "htx_live",
) -> Dict[str, object]:
    if not klines:
        raise ValueError("klines are required")

    logs = _build_logs(strategy, klines, fine_klines_map or {})
    return {
        "engine": "htx_paper",
        "source": data_source,
        "paperMode": True,
        "executionLogs": [log.to_dict() for log in logs],
    }


def _build_logs(
    strategy: Strategy,
    klines: List[Kline],
    fine_klines_map: Dict[str, List[Kline]],
) -> List[ExecutionLog]:
    first = klines[0]
    last = klines[-1]
    entry_price = _entry_price(first, fine_klines_map)
    quantity = (strategy.capital * strategy.risk.position_size_percent / 100) / entry_price
    stop_price = entry_price * (1 - strategy.exit.stop_loss_percent / 100)
    take_price = entry_price * (1 + strategy.exit.take_profit_percent / 100)

    logs = [
        _log(
            timestamp=first.timestamp,
            event="paper_order_created",
            status="created",
            strategy=strategy,
            price=entry_price,
            quantity=quantity,
            message="HTX paper order created from HTX market data. No real HTX order was sent.",
        ),
        _log(
            timestamp=first.timestamp,
            event="paper_order_filled",
            status="filled",
            strategy=strategy,
            price=entry_price,
            quantity=quantity,
            message="HTX paper order filled at HTX market close price. No real HTX order was sent.",
        ),
    ]

    for kline in klines[1:]:
        for candle in fine_klines_map.get(kline.timestamp, [kline]):
            if candle.low <= stop_price:
                logs.append(
                    _log(
                        timestamp=candle.timestamp,
                        event="paper_stop_loss_triggered",
                        status="closed",
                        strategy=strategy,
                        price=stop_price,
                        quantity=quantity,
                        message="HTX paper stop loss triggered. No real HTX order was sent.",
                    )
                )
                return logs
            if candle.high >= take_price:
                logs.append(
                    _log(
                        timestamp=candle.timestamp,
                        event="paper_take_profit_triggered",
                        status="closed",
                        strategy=strategy,
                        price=take_price,
                        quantity=quantity,
                        message="HTX paper take profit triggered. No real HTX order was sent.",
                    )
                )
                return logs

    logs.append(
        _log(
            timestamp=last.timestamp,
            event="paper_manual_stop",
            status="closed",
            strategy=strategy,
            price=last.close,
            quantity=quantity,
            message="HTX paper execution ended at the last available candle. No real HTX order was sent.",
        )
    )
    return logs


def _entry_price(first: Kline, fine_klines_map: Dict[str, List[Kline]]) -> float:
    fine = fine_klines_map.get(first.timestamp, [])
    if fine:
        return fine[0].close
    return first.close


def _log(
    timestamp: str,
    event: str,
    status: str,
    strategy: Strategy,
    price: float,
    quantity: float,
    message: str,
) -> ExecutionLog:
    return ExecutionLog(
        timestamp=timestamp,
        event=event,
        status=status,
        symbol=strategy.symbol,
        price=round(price, 8),
        quantity=round(quantity, 8),
        message=message,
    )
```

- [ ] **Step 4: Run take-profit test to verify it passes**

Run:

```bash
cd backend
python3 -m pytest tests/test_htx_paper_execution.py::test_htx_paper_execution_take_profit_uses_htx_source_and_never_claims_real_order -v
```

Expected: PASS.

- [ ] **Step 5: Add stop-loss, manual-stop, and fine-candle tests**

Append to `backend/tests/test_htx_paper_execution.py`:

```python
def test_htx_paper_execution_stop_loss():
    result = run_htx_paper_execution(
        _strategy(),
        [
            _kline("1", 100, 101, 99, 100),
            _kline("2", 100, 101, 96, 97),
        ],
        data_source="htx_cached",
    )

    assert result["source"] == "htx_cached"
    assert result["executionLogs"][-1]["event"] == "paper_stop_loss_triggered"
    assert result["executionLogs"][-1]["status"] == "closed"


def test_htx_paper_execution_manual_stop_when_no_exit_rule_hits():
    result = run_htx_paper_execution(
        _strategy(),
        [
            _kline("1", 100, 101, 99, 100),
            _kline("2", 100, 105, 99, 104),
        ],
        data_source="local_sample",
    )

    assert result["source"] == "local_sample"
    assert result["executionLogs"][-1]["event"] == "paper_manual_stop"


def test_htx_paper_execution_uses_fine_candle_resolution_before_coarse_high_low():
    result = run_htx_paper_execution(
        _strategy(),
        [
            _kline("1", 100, 101, 99, 100),
            _kline("2", 100, 120, 90, 100),
        ],
        fine_klines_map={
            "2": [
                _kline("2a", 100, 101, 96, 97),
                _kline("2b", 97, 112, 97, 111),
            ]
        },
        data_source="htx_live",
    )

    assert result["executionLogs"][-1]["event"] == "paper_stop_loss_triggered"
    assert result["executionLogs"][-1]["timestamp"] == "2a"
```

- [ ] **Step 6: Run all service tests**

Run:

```bash
cd backend
python3 -m pytest tests/test_htx_paper_execution.py -v
```

Expected: 4 PASS.

- [ ] **Step 7: Commit**

```bash
git add backend/app/services/htx_paper_execution.py backend/tests/test_htx_paper_execution.py
git commit -m "feat: add HTX paper execution service"
```

---

### Task 2: Expose HTX Paper Execution API

**Files:**
- Modify: `backend/app/api/trade.py`
- Test: `backend/tests/test_api_routes.py`

**Interfaces:**
- Consumes: `run_htx_paper_execution(strategy, klines, fine_klines_map, data_source)` from Task 1
- Produces: `POST /api/trade/htx-paper`
- Request shape:

```json
{
  "strategy": { "symbol": "BTC/USDT", "timeframe": "1h", "capital": 1000, "entry": {}, "exit": {}, "risk": {} },
  "klines": [],
  "limit": 30
}
```

- Response shape:

```json
{
  "engine": "htx_paper",
  "source": "htx_live",
  "paperMode": true,
  "executionLogs": []
}
```

- [ ] **Step 1: Write failing API route test**

Append to `backend/tests/test_api_routes.py`:

```python
def test_htx_paper_trade_endpoint_uses_htx_market_source(client, monkeypatch):
    from app.models.market import Kline
    from app.services import htx_market

    strategy = {
        "symbol": "BTC/USDT",
        "timeframe": "1h",
        "capital": 1000,
        "entry": {"type": "price_drop", "dropPercent": 5},
        "exit": {"takeProfitPercent": 10, "stopLossPercent": 3},
        "risk": {"maxDrawdownPercent": 5, "positionSizePercent": 30, "riskLevel": "medium"},
    }
    market = {
        "symbol": "BTC/USDT",
        "timeframe": "1h",
        "source": "htx_live",
        "metadata": {"endpoint": "https://api.htx.com/market/history/kline"},
        "klines": [
            Kline(timestamp="1", open=99, high=101, low=98, close=100, volume=10),
            Kline(timestamp="2", open=100, high=112, low=99, close=111, volume=10),
        ],
    }
    monkeypatch.setattr(htx_market, "get_klines_with_fine", lambda symbol, timeframe, limit: market)

    response = client.post("/api/trade/htx-paper", json={"strategy": strategy, "limit": 30})

    assert response.status_code == 200
    payload = response.json()
    assert payload["engine"] == "htx_paper"
    assert payload["source"] == "htx_live"
    assert payload["paperMode"] is True
    assert payload["executionLogs"][-1]["event"] == "paper_take_profit_triggered"
    assert "No real HTX order was sent" in payload["executionLogs"][0]["message"]
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
cd backend
python3 -m pytest tests/test_api_routes.py::test_htx_paper_trade_endpoint_uses_htx_market_source -v
```

Expected: FAIL with HTTP 404 because `/api/trade/htx-paper` is not defined.

- [ ] **Step 3: Add route implementation**

Modify `backend/app/api/trade.py` to:

```python
from fastapi import APIRouter, HTTPException

from app.models.market import Kline
from app.models.strategy import Strategy
from app.services.htx_market import get_klines, get_klines_with_fine
from app.services.htx_paper_execution import run_htx_paper_execution
from app.services.simulator import simulate_trade


router = APIRouter(prefix="/api/trade", tags=["trade"])


@router.post("/simulate")
def simulate(payload: dict):
    try:
        strategy = Strategy.from_dict(payload["strategy"])
        if payload.get("klines"):
            klines = [Kline.from_dict(item) for item in payload["klines"]]
        else:
            klines = get_klines(strategy.symbol, strategy.timeframe, int(payload.get("limit", 30)))["klines"]
        return {"executionLogs": [item.to_dict() for item in simulate_trade(strategy, klines)]}
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/htx-paper")
def htx_paper(payload: dict):
    try:
        strategy = Strategy.from_dict(payload["strategy"])
        if payload.get("klines"):
            klines = [Kline.from_dict(item) for item in payload["klines"]]
            market_source = str(payload.get("source", "request_payload"))
            fine_klines_map = None
        else:
            market = get_klines_with_fine(strategy.symbol, strategy.timeframe, int(payload.get("limit", 30)))
            klines = market["klines"]
            market_source = str(market["source"])
            fine_klines_map = market.get("fineKlines")
        return run_htx_paper_execution(
            strategy,
            klines,
            fine_klines_map=fine_klines_map,
            data_source=market_source,
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
```

- [ ] **Step 4: Run API route test**

Run:

```bash
cd backend
python3 -m pytest tests/test_api_routes.py::test_htx_paper_trade_endpoint_uses_htx_market_source -v
```

Expected: PASS.

- [ ] **Step 5: Run backend trade and proof related tests**

Run:

```bash
cd backend
python3 -m pytest tests/test_api_routes.py tests/test_htx_paper_execution.py tests/test_proof_hasher.py -v
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add backend/app/api/trade.py backend/tests/test_api_routes.py
git commit -m "feat: expose HTX paper trade API"
```

---

### Task 3: Add Frontend Backend Client for HTX Paper Execution

**Files:**
- Create: `frontend/src/api/backend.ts`
- Modify: `frontend/src/types.ts`

**Interfaces:**
- Consumes: `POST /api/trade/htx-paper`, `POST /api/proof/hash`
- Produces:
  - `runHtxPaperExecution(strategy: Strategy, limit?: number): Promise<HtxPaperExecutionResult>`
  - `generateBackendProof(strategy: Strategy, backtest: BacktestResult, executionLogs: ExecutionLog[], version?: string): Promise<ProofRecord>`

- [ ] **Step 1: Add frontend result types**

Modify `frontend/src/types.ts` by adding these types at the bottom of the file:

```ts
export interface HtxPaperExecutionResult {
  engine: "htx_paper";
  source: string;
  paperMode: true;
  executionLogs: ExecutionLog[];
}

export interface BackendProofRecord {
  version: string;
  timestamp: string;
  strategyHash: string;
  backtestHash: string;
  executionLogHash: string;
  combinedHash: string;
}
```

- [ ] **Step 2: Create backend API client**

Create `frontend/src/api/backend.ts`:

```ts
import type {
  BacktestResult,
  BackendProofRecord,
  ExecutionLog,
  HtxPaperExecutionResult,
  Strategy,
} from "../types";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

async function postJson<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const text = await response.text();
  const payload = text ? JSON.parse(text) : undefined;
  if (!response.ok) {
    const detail = payload?.detail ? String(payload.detail) : `HTTP ${response.status}`;
    throw new Error(`${path} failed: ${detail}`);
  }
  return payload as T;
}

export async function runHtxPaperExecution(
  strategy: Strategy,
  limit = 30,
): Promise<HtxPaperExecutionResult> {
  return postJson<HtxPaperExecutionResult>("/api/trade/htx-paper", { strategy, limit });
}

export async function generateBackendProof(
  strategy: Strategy,
  backtest: BacktestResult,
  executionLogs: ExecutionLog[],
  version = "v1",
): Promise<BackendProofRecord> {
  return postJson<BackendProofRecord>("/api/proof/hash", {
    strategy,
    backtest,
    executionLogs,
    version,
  });
}
```

- [ ] **Step 3: Run TypeScript check to reveal integration errors**

Run:

```bash
cd frontend
npx tsc --noEmit
```

Expected: FAIL only if existing `types.ts` names differ. If `ExecutionLog`, `Strategy`, or `BacktestResult` are named differently, update the import names in `frontend/src/api/backend.ts` to the existing exported names and rerun.

- [ ] **Step 4: Run TypeScript check again**

Run:

```bash
cd frontend
npx tsc --noEmit
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/api/backend.ts frontend/src/types.ts
git commit -m "feat: add frontend HTX paper API client"
```

---

### Task 4: Make HTX Paper Execution the Default Demo Execution Path

**Files:**
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/components/OrdersTable.tsx` if it hardcodes “simulated” copy
- Modify: `frontend/src/components/ProofPanel.tsx` only if it assumes client-only proof

**Interfaces:**
- Consumes: `runHtxPaperExecution(strategy, limit)` and `generateBackendProof(strategy, backtest, executionLogs, version)` from Task 3
- Produces: UI state where the default execution logs come from `/api/trade/htx-paper`

- [ ] **Step 1: Identify current execution call site**

Run:

```bash
cd frontend
rg "simulate|executionLogs|generateProof|Proof" src/App.tsx src/components src/lib
```

Expected: output includes the place where `executionLogs` are computed and proof is generated. Use that block for the next step.

- [ ] **Step 2: Replace default execution block with backend HTX paper execution**

In `frontend/src/App.tsx`, add imports:

```ts
import { generateBackendProof, runHtxPaperExecution } from "./api/backend";
```

In the main demo/run handler, after a valid `strategy` and `backtest` exist, replace the old simulated execution call with:

```ts
let nextExecutionLogs = executionLogs;
let nextProof = proof;

try {
  const paperResult = await runHtxPaperExecution(strategy, 30);
  nextExecutionLogs = paperResult.executionLogs;
  setExecutionLogs(nextExecutionLogs);
  setExecutionSource(`${paperResult.engine}:${paperResult.source}`);
} catch (error) {
  const message = error instanceof Error ? error.message : String(error);
  setStatusMessage(`HTX paper execution unavailable, using local preview: ${message}`);
}

try {
  nextProof = await generateBackendProof(strategy, backtest, nextExecutionLogs, "v1");
  setProof(nextProof);
} catch (error) {
  const message = error instanceof Error ? error.message : String(error);
  setStatusMessage(`Backend proof unavailable, using local proof preview: ${message}`);
}
```

If `setExecutionSource`, `setStatusMessage`, `setExecutionLogs`, or `setProof` do not exist, create local state at the top of `App`:

```ts
const [executionSource, setExecutionSource] = useState("local_preview");
const [statusMessage, setStatusMessage] = useState("");
```

Use the existing state setters for execution logs and proof if they already exist.

- [ ] **Step 3: Update visible copy so HTX is the primary story**

Search:

```bash
cd frontend
rg "HTX|simulated execution|mock order|real exchange|paper" src
```

Replace final demo copy with these exact phrases where user-visible:

```text
HTX paper execution
No real HTX order was sent
HTX market-data backed strategy workflow
```

Do not use these final-demo phrases:

```text
legacy paper trade
live HTX order
profit promise
automatic profitable trading
```

- [ ] **Step 4: Run TypeScript check**

Run:

```bash
cd frontend
npx tsc --noEmit
```

Expected: PASS.

- [ ] **Step 5: Run frontend production build**

Run:

```bash
cd frontend
npm run build
```

Expected: PASS and `dist/` generated.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/App.tsx frontend/src/components/OrdersTable.tsx frontend/src/components/ProofPanel.tsx
git commit -m "feat: use HTX paper execution in demo flow"
```

---

### Task 5: Add Hummingbot HTX Connector Probe as Optional P1 Check

**Files:**
- Modify: `backend/app/services/hummingbot_client.py`
- Modify: `backend/app/services/hb_facade.py`
- Test: `backend/tests/test_hb_facade.py`

**Interfaces:**
- Consumes: existing `HummingbotClient.list_connectors()`
- Produces: `hb_facade.get_htx_connector_status() -> dict`
- API route can be added to `backend/app/api/hb.py` as `GET /api/hb/htx-connector` if the team wants a frontend-visible probe.

- [ ] **Step 1: Write failing facade test**

Append to `backend/tests/test_hb_facade.py`:

```python
def test_htx_connector_status_detects_huobi_or_htx(monkeypatch):
    from app.services import hb_facade

    class FakeClient:
        def is_reachable(self):
            return True

        def list_connectors(self):
            return [
                {"name": "binance"},
                {"name": "huobi"},
            ]

    monkeypatch.setattr(hb_facade, "_client", lambda: FakeClient())
    monkeypatch.setattr(hb_facade, "_hb_enabled", lambda: True)

    status = hb_facade.get_htx_connector_status()

    assert status == {
        "reachable": True,
        "supported": True,
        "connector": "huobi",
        "paperTradeP1": True,
        "message": "Hummingbot HTX/Huobi connector is available for P1 paper-trade validation.",
    }
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
cd backend
python3 -m pytest tests/test_hb_facade.py::test_htx_connector_status_detects_huobi_or_htx -v
```

Expected: FAIL with `AttributeError: module 'app.services.hb_facade' has no attribute 'get_htx_connector_status'`.

- [ ] **Step 3: Implement connector probe**

Append to `backend/app/services/hb_facade.py`:

```python
def get_htx_connector_status() -> Dict[str, Any]:
    if not _hb_enabled():
        return {
            "reachable": False,
            "supported": False,
            "connector": "",
            "paperTradeP1": False,
            "message": "Hummingbot is disabled; use HTX paper execution adapter for P0.",
        }
    try:
        client = _client()
        if not client.is_reachable():
            return {
                "reachable": False,
                "supported": False,
                "connector": "",
                "paperTradeP1": False,
                "message": "Hummingbot API is unreachable; use HTX paper execution adapter for P0.",
            }
        connectors = client.list_connectors()
        names = []
        for item in connectors:
            if isinstance(item, dict):
                names.append(str(item.get("name", "")).lower())
            else:
                names.append(str(item).lower())
        for candidate in ("htx", "huobi"):
            if candidate in names:
                return {
                    "reachable": True,
                    "supported": True,
                    "connector": candidate,
                    "paperTradeP1": True,
                    "message": "Hummingbot HTX/Huobi connector is available for P1 paper-trade validation.",
                }
        return {
            "reachable": True,
            "supported": False,
            "connector": "",
            "paperTradeP1": False,
            "message": "Hummingbot HTX/Huobi connector is not available; use HTX paper execution adapter for P0.",
        }
    except Exception as exc:
        return {
            "reachable": False,
            "supported": False,
            "connector": "",
            "paperTradeP1": False,
            "message": f"Hummingbot connector probe failed: {exc}",
        }
```

- [ ] **Step 4: Add optional route**

Modify `backend/app/api/hb.py`:

```python
@router.get("/htx-connector")
def htx_connector():
    return hb_facade.get_htx_connector_status()
```

- [ ] **Step 5: Run Hummingbot facade tests**

Run:

```bash
cd backend
python3 -m pytest tests/test_hb_facade.py -v
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/hb_facade.py backend/app/api/hb.py backend/tests/test_hb_facade.py
git commit -m "feat: add Hummingbot HTX connector probe"
```

---

### Task 6: Update Docs and Demo Script for HTX-Only Mainline

**Files:**
- Modify: `docs/htx-integration.md`
- Modify: `docs/pitch/demo-script.md`
- Modify: `docs/pitch/deck-outline.md`
- Modify: `README.md`

**Interfaces:**
- Consumes: the implemented API route `/api/trade/htx-paper`
- Produces: final public copy that positions HTX API as P0 and Hummingbot as optional P1

- [ ] **Step 1: Update HTX integration doc**

In `docs/htx-integration.md`, add this section under “Current MVP Integration”:

```markdown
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
```

- [ ] **Step 2: Update demo script**

In `docs/pitch/demo-script.md`, replace the simulated execution section with:

```markdown
### 3:00-3:35 HTX Paper Execution

Point to:

- HTX paper order created.
- HTX paper order filled.
- Take-profit or stop-loss trigger.
- “No real HTX order was sent” safety label.

Explain:

“The MVP uses HTX market-data backed paper execution. It shows how the strategy would move through an order lifecycle without custodying funds or sending live HTX orders.”
```

- [ ] **Step 3: Update pitch deck outline**

In `docs/pitch/deck-outline.md`, update the HTX slide bullets to:

```markdown
Current MVP:

- HTX-compatible public K-line adapter.
- BTC/USDT and ETH/USDT trading pairs.
- Live HTX data, cached HTX snapshot, and local sample fallback.
- HTX-driven backtesting.
- HTX paper execution workflow with no real-money orders.

Future:

- Read-only HTX account import.
- Hummingbot HTX/Huobi connector validation.
- Optional real HTX trading API integration only after explicit authorization and risk gates.
```

- [ ] **Step 4: Update README submission wording**

In `README.md`, ensure the “Submission Checklist” and “Local Run” sections do not mention the legacy exchange path as the main demo path. Add this bullet under HTX integration:

```markdown
- HTX paper execution is used for the MVP execution demo. No real HTX order is sent.
```

- [ ] **Step 5: Run copy safety scan**

Run:

```bash
rg -n "HTX|paper execution|mock order|live HTX order" README.md docs frontend/src backend/app
```

Expected:

- No legacy exchange references in final pitch/demo/README public copy.
- No profit-promise language.
- Any `real HTX order` occurrence must be part of the phrase `No real HTX order was sent`.

- [ ] **Step 6: Commit**

```bash
git add README.md docs/htx-integration.md docs/pitch/demo-script.md docs/pitch/deck-outline.md
git commit -m "docs: make HTX API the final demo mainline"
```

---

### Task 7: End-to-End Verification for July 3 Freeze

**Files:**
- No source file changes expected
- May update: `docs/qa-demo/README.md`

**Interfaces:**
- Consumes all previous tasks
- Produces final acceptance evidence for demo recording

- [ ] **Step 1: Run backend tests**

Run:

```bash
cd backend
python3 -m pytest -v
```

Expected: all tests PASS.

- [ ] **Step 2: Run frontend typecheck and build**

Run:

```bash
cd frontend
npx tsc --noEmit
npm run build
```

Expected: both commands PASS.

- [ ] **Step 3: Start backend**

Run:

```bash
cd backend
python3 -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Expected: server starts and logs `Uvicorn running on http://127.0.0.1:8000`.

- [ ] **Step 4: Verify HTX paper endpoint manually**

Run in a second terminal:

```bash
curl -s http://127.0.0.1:8000/api/health
```

Expected:

```json
{"status":"ok","service":"htx-ai-trader"}
```

Run:

```bash
curl -s -X POST http://127.0.0.1:8000/api/trade/htx-paper \
  -H 'Content-Type: application/json' \
  -d '{"strategy":{"symbol":"BTC/USDT","timeframe":"1h","capital":1000,"entry":{"type":"price_drop","dropPercent":5},"exit":{"takeProfitPercent":10,"stopLossPercent":3},"risk":{"maxDrawdownPercent":5,"positionSizePercent":30,"riskLevel":"medium"}},"limit":30}'
```

Expected response contains:

```json
{
  "engine": "htx_paper",
  "paperMode": true,
  "executionLogs": []
}
```

The `executionLogs` array must contain at least `paper_order_created` and `paper_order_filled`.

- [ ] **Step 5: Start frontend**

Run:

```bash
cd frontend
npm run dev
```

Expected: Vite dev server starts on `http://127.0.0.1:5173`.

- [ ] **Step 6: Record demo acceptance result**

Modify `docs/qa-demo/README.md` by adding:

```markdown
## Final HTX API Demo Acceptance

- [ ] Backend test suite passed.
- [ ] Frontend TypeScript check passed.
- [ ] Frontend production build passed.
- [ ] `/api/trade/htx-paper` returned `engine: "htx_paper"`.
- [ ] Execution logs displayed “No real HTX order was sent.”
- [ ] Proof hash changed when execution logs changed.
- [ ] Demo script uses HTX API as the mainline and does not use the legacy exchange path as the final story.
```

Check the boxes only after each item has been observed.

- [ ] **Step 7: Commit**

```bash
git add docs/qa-demo/README.md
git commit -m "docs: add final HTX demo acceptance checklist"
```

---

## Self-Review

**Spec coverage:**  
The plan covers HTX API as P0 through the existing `htx_market` adapter, adds HTX paper execution, exposes an API route, wires frontend calls, preserves proof hashing, updates public docs, and leaves Hummingbot HTX connector validation as P1. Real HTX order placement, legacy exchange final-demo usage, and complex proof systems are explicitly excluded from P0.

**Placeholder scan:**  
No placeholder markers, empty task, “similar to,” or undefined future implementation steps remain. Each code task includes concrete test code, implementation code, commands, and expected outcomes.

**Type consistency:**  
Backend interfaces consistently use `Strategy`, `Kline`, `ExecutionLog`, and `run_htx_paper_execution(...)`. Frontend interfaces consistently use `HtxPaperExecutionResult`, `BackendProofRecord`, `runHtxPaperExecution(...)`, and `generateBackendProof(...)`.
