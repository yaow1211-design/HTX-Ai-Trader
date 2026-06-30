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
