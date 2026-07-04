from typing import Dict, List, Optional

from app.models.market import Kline
from app.models.strategy import Strategy
from app.models.trade import ExecutionLog


def simulate_trade(
    strategy: Strategy,
    klines: List[Kline],
    fine_klines_map: Optional[Dict[str, List[Kline]]] = None,
) -> List[ExecutionLog]:
    if not klines:
        raise ValueError("klines are required")

    logs: List[ExecutionLog] = []
    first = klines[0]
    last = klines[-1]
    entry_price = first.close
    fine_entry = (fine_klines_map or {}).get(first.timestamp)
    if fine_entry:
        for sub in fine_entry:
            if sub.close is not None:
                entry_price = sub.close
                break
    quantity = (strategy.capital * strategy.risk.position_size_percent / 100) / entry_price

    logs.append(
        ExecutionLog(
            timestamp=first.timestamp,
            event="order_created",
            status="created",
            symbol=strategy.symbol,
            price=round(entry_price, 8),
            quantity=round(quantity, 8),
            message="Local preview entry order created. No real HTX order was sent.",
        )
    )
    logs.append(
        ExecutionLog(
            timestamp=first.timestamp,
            event="order_filled",
            status="filled",
            symbol=strategy.symbol,
            price=round(entry_price, 8),
            quantity=round(quantity, 8),
            message="Local preview order filled at sample market close price. No real HTX order was sent.",
        )
    )

    stop_price = entry_price * (1 - strategy.exit.stop_loss_percent / 100)
    take_price = entry_price * (1 + strategy.exit.take_profit_percent / 100)
    for kline in klines[1:]:
        fine_klines = (fine_klines_map or {}).get(kline.timestamp)
        if fine_klines:
            for sub in fine_klines:
                if sub.low <= stop_price:
                    logs.append(
                        ExecutionLog(
                            timestamp=sub.timestamp,
                            event="stop_loss_triggered",
                            status="closed",
                            symbol=strategy.symbol,
                            price=round(stop_price, 8),
                            quantity=round(quantity, 8),
                            message="Local preview stop loss triggered via sub-candle resolution. No real HTX order was sent.",
                        )
                    )
                    return logs
                if sub.high >= take_price:
                    logs.append(
                        ExecutionLog(
                            timestamp=sub.timestamp,
                            event="take_profit_triggered",
                            status="closed",
                            symbol=strategy.symbol,
                            price=round(take_price, 8),
                            quantity=round(quantity, 8),
                            message="Local preview take profit triggered via sub-candle resolution. No real HTX order was sent.",
                        )
                    )
                    return logs
        else:
            if kline.low <= stop_price:
                logs.append(
                    ExecutionLog(
                        timestamp=kline.timestamp,
                        event="stop_loss_triggered",
                        status="closed",
                        symbol=strategy.symbol,
                        price=round(stop_price, 8),
                        quantity=round(quantity, 8),
                        message="Local preview stop loss triggered. No real HTX order was sent.",
                    )
                )
                return logs
            if kline.high >= take_price:
                logs.append(
                    ExecutionLog(
                        timestamp=kline.timestamp,
                        event="take_profit_triggered",
                        status="closed",
                        symbol=strategy.symbol,
                        price=round(take_price, 8),
                        quantity=round(quantity, 8),
                        message="Local preview take profit triggered. No real HTX order was sent.",
                    )
                )
                return logs

    logs.append(
        ExecutionLog(
            timestamp=last.timestamp,
            event="manual_stop",
            status="closed",
            symbol=strategy.symbol,
            price=round(last.close, 8),
            quantity=round(quantity, 8),
            message="Local preview execution ended at the last available candle. No real HTX order was sent.",
        )
    )
    return logs
