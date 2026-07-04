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

    strategy.validate()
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
        candles = fine_klines_map.get(kline.timestamp) or [kline]
        for candle in candles:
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
