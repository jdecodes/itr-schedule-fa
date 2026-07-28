from pathlib import Path

import pytest

from itr_schedule_fa import ScheduleFA
from itr_schedule_fa.factory import supported_brokers, supported_tickers

root = Path(__file__).parent / "data"
holding_file = root / "holdings.xlsx"


def test_ticker_validation():
    tickers = supported_tickers()

    # Ensure the API returns something sensible
    assert len(tickers) >= 3

    # Test a few valid tickers
    for ticker in tickers[:5]:
        fa = ScheduleFA(
            ticker=ticker,
            year=2025,
            broker="etrade",
        )
        assert fa.ticker == ticker

    # Create invalid tickers by modifying valid ones
    invalid_tickers = []

    for ticker in tickers[:5]:
        # Remove last character (AAPL -> AAP)
        invalid_tickers.append(ticker[:-1])

        # Add an extra character (AAPL -> AAPLX)
        invalid_tickers.append(ticker + "X")

    for ticker in invalid_tickers:
        with pytest.raises(ValueError, match="Unsupported ticker"):
            ScheduleFA(
                ticker=ticker,
                year=2025,
                broker="etrade",
            )


def test_broker_validation():
    ticker = supported_tickers()[0]

    # Valid brokers
    for broker in supported_brokers():
        fa = ScheduleFA(
            ticker=ticker,
            year=2025,
            broker=broker,
        )
        assert fa.broker == broker

    # Invalid brokers
    for broker in ["etrades", "foo", "ibkr", "schwaab"]:
        with pytest.raises(ValueError, match="Unsupported broker"):
            ScheduleFA(
                ticker=ticker,
                year=2025,
                broker=broker,
            )


def test_holdings_ticker_mismatch():
    """Holdings sheet is for QCOM; any other supported ticker should fail."""
    tickers = supported_tickers()
    for ticker in tickers:
        if ticker == "QCOM":
            continue

        fa = ScheduleFA(
            ticker=ticker,
            year=2025,
            broker="etrade",
        )

        fa.set_data(
            owned=holding_file,
        )

        with pytest.raises(
            ValueError,
            match=rf"Expected '{ticker}'.*QCOM",
        ):
            fa.generate()
