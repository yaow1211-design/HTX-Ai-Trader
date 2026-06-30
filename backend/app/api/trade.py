from fastapi import APIRouter, HTTPException

from app.models.market import Kline
from app.models.strategy import Strategy
from app.services import htx_market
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
            klines = htx_market.get_klines(strategy.symbol, strategy.timeframe, int(payload.get("limit", 30)))[
                "klines"
            ]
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
            market = htx_market.get_klines_with_fine(strategy.symbol, strategy.timeframe, int(payload.get("limit", 30)))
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
