from fastapi.testclient import TestClient

from app.main import app
from app.models.market import Kline
from app.services.proof_hasher import generate_proof
from app.services.htx_market import load_sample_klines


client = TestClient(app)


def _sample_market_with_fine(symbol="BTC/USDT", timeframe="1h", limit=120):
    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "source": "local_sample",
        "metadata": {},
        "klines": load_sample_klines(symbol, timeframe, limit),
        "fineKlines": None,
    }


def test_health_route_returns_service_status():
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "htx-ai-trader"}


def test_hb_htx_connector_route_returns_probe_status(monkeypatch):
    monkeypatch.setattr(
        "app.api.hb.hb_facade.get_htx_connector_status",
        lambda: {
            "reachable": True,
            "supported": True,
            "connector": "huobi",
            "paperTradeP1": True,
            "message": "Hummingbot HTX/Huobi connector is available for P1 paper-trade validation.",
        },
    )

    response = client.get("/api/hb/htx-connector")

    assert response.status_code == 200
    assert response.json()["connector"] == "huobi"
    assert response.json()["paperTradeP1"] is True


def test_strategy_parse_route_returns_strategy_json():
    response = client.post(
        "/api/strategy/parse",
        json={"text": "Use 1000 USDT on BTC/USDT. Buy drop 5%, take profit 10%, stop loss 3%."},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["strategy"]["symbol"] == "BTC/USDT"
    assert payload["strategy"]["entry"]["dropPercent"] == 5.0
    assert payload["strategy"]["exit"]["takeProfitPercent"] == 10.0
    assert payload["strategy"]["exit"]["stopLossPercent"] == 3.0


def test_strategy_parse_route_rejects_empty_text():
    response = client.post("/api/strategy/parse", json={"text": ""})

    assert response.status_code == 400
    assert "strategy text is required" in response.json()["detail"]


def test_demo_run_route_uses_htx_paper_execution_even_when_hummingbot_is_reachable(monkeypatch):
    market = {
        "symbol": "BTC/USDT",
        "timeframe": "1h",
        "source": "htx_live",
        "metadata": {"endpoint": "https://api.htx.com/market/history/kline"},
        "klines": [
            Kline(timestamp="1", open=100, high=101, low=99, close=100, volume=10),
            Kline(timestamp="2", open=100, high=112, low=99, close=111, volume=10),
        ],
        "fineKlines": None,
    }
    monkeypatch.setattr("app.services.demo_runner.get_klines_with_fine", lambda *_args, **_kwargs: market)
    monkeypatch.setattr("app.services.demo_runner.hb_health", lambda: {"reachable": True, "engine": "hummingbot"})
    monkeypatch.setattr(
        "app.services.demo_runner.hb_run_backtest",
        lambda *_args, **_kwargs: {
            "symbol": "BTC/USDT",
            "timeframe": "1h",
            "dataSource": "hummingbot",
            "initialCapital": 1000,
            "finalEquity": 1100,
            "totalReturnPercent": 10.0,
            "buyHoldReturnPercent": 8.0,
            "winRatePercent": 100.0,
            "maxDrawdownPercent": 2.0,
            "tradeCount": 1,
            "profitLossRatio": 2.0,
            "feeRate": 0.001,
            "trades": [
                {
                    "entryTime": "1",
                    "exitTime": "2",
                    "entryPrice": 100,
                    "exitPrice": 111,
                    "quantity": 1,
                    "grossPnl": 11,
                    "netPnl": 10,
                    "returnPercent": 10,
                    "exitReason": "take_profit",
                }
            ],
            "equityCurve": [{"timestamp": "1", "equity": 1000}, {"timestamp": "2", "equity": 1100}],
        },
    )

    response = client.post(
        "/api/demo/run",
        json={"text": "Use 1000 USDT on BTC/USDT. Buy drop 5%, take profit 10%, stop loss 3%, max drawdown 5%."},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["market"]["source"] == "htx_live"
    assert payload["market"]["metadata"] == {"endpoint": "https://api.htx.com/market/history/kline"}
    assert payload["strategy"]["symbol"] == "BTC/USDT"
    assert payload["backtest"]["tradeCount"] >= 1
    assert payload["risk"]["executionRecommendation"]
    assert payload["executionLogs"]
    assert payload["engine"]["backtest"] == "hummingbot"
    assert payload["engine"]["execution"] == "htx_paper"
    assert payload["engine"]["executionSource"] == "htx_live"
    assert payload["engine"]["executionPaperMode"] is True
    assert payload["executionLogs"][0]["event"] == "paper_order_created"
    assert payload["executionLogs"][-1]["event"] == "paper_take_profit_triggered"
    assert payload["executionLogs"][0]["message"] == "HTX paper order created from HTX market data. No real HTX order was sent."
    assert all("No real HTX order was sent" in item["message"] for item in payload["executionLogs"])

    regenerated = generate_proof(
        payload["strategy"],
        payload["backtest"],
        payload["executionLogs"],
        version=payload["strategy"]["version"],
    ).to_dict()
    assert payload["proof"]["executionLogHash"] == regenerated["executionLogHash"]
    assert payload["proof"]["combinedHash"] == regenerated["combinedHash"]


def test_backtest_route_runs_with_payload_klines():
    strategy_response = client.post(
        "/api/strategy/parse",
        json={"text": "Use 1000 USDT on BTC/USDT. Buy drop 5%, take profit 10%, stop loss 3%."},
    )
    klines = [item.to_dict() for item in load_sample_klines("BTC/USDT", "1h", 120)]

    response = client.post(
        "/api/backtest/run",
        json={
            "strategy": strategy_response.json()["strategy"],
            "klines": klines,
            "dataSource": "test_payload",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["dataSource"] == "test_payload"
    assert payload["tradeCount"] >= 1
    assert payload["equityCurve"]


def test_market_route_returns_metadata(monkeypatch):
    metadata = {
        "fetchedAt": "2026-06-23T14:30:00Z",
        "endpoint": "https://api.htx.com/market/history/kline?symbol=btcusdt&period=60min&size=2",
        "symbol": "BTC/USDT",
        "timeframe": "1h",
        "count": 2,
    }

    def _cached_market(symbol="BTC/USDT", timeframe="1h", limit=120):
        market = _sample_market_with_fine(symbol, timeframe, limit)
        market["source"] = "htx_cached"
        market["metadata"] = metadata
        return market

    monkeypatch.setattr("app.api.market.get_klines", _cached_market)

    response = client.get("/api/market/klines?symbol=BTC/USDT&timeframe=1h&limit=2")

    assert response.status_code == 200
    payload = response.json()
    assert payload["source"] == "htx_cached"
    assert payload["metadata"] == metadata
    assert payload["klines"]


def test_htx_paper_trade_endpoint_uses_htx_market_source(monkeypatch):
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
