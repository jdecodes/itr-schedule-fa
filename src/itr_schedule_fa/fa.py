from __future__ import annotations

from pathlib import Path

from .calculator import generate_schedule_fa
from .factory import get_parser, supported_brokers, supported_tickers


class ScheduleFA:
    def __init__(self, ticker: str, year: int, broker: str):
        self.ticker = ticker.upper()
        self.year = year
        self.broker = broker.lower()

        _validate(self)

        self._owned = None
        self._sold_within_reporting_year = None
        self._sold_after_reporting_year = None

    def set_data(
        self,
        *,
        owned: str | Path,
        sold_within_reporting_year: str | Path | None = None,
        sold_after_reporting_year: str | Path | None = None,
    ) -> None:
        self._owned = Path(owned)
        self._sold_within_reporting_year = (
            Path(sold_within_reporting_year) if sold_within_reporting_year is not None else None
        )
        self._sold_after_reporting_year = (
            Path(sold_after_reporting_year) if sold_after_reporting_year is not None else None
        )

    def generate(self):
        parser = get_parser(self.broker)()

        holdings = parser.parse(
            owned=self._owned,
            sold_within_reporting_year=self._sold_within_reporting_year,
            sold_after_reporting_year=self._sold_after_reporting_year,
        )

        # move to calculate ??
        symbols = holdings.owned["Symbol"].dropna().str.upper().unique()

        if len(symbols) != 1:
            raise ValueError("The holdings file must contain exactly one stock symbol.")

        if symbols[0] != self.ticker:
            raise ValueError(
                f"Ticker mismatch. Expected '{self.ticker}', "
                f"but the holdings file contains '{symbols[0]}'."
            )

        return generate_schedule_fa(
            ticker=self.ticker,
            reporting_year=self.year,
            holdings=holdings,
        )


def _validate(self):
    brokers = supported_brokers()

    if self.broker not in brokers:
        raise ValueError(
            f"Unsupported broker '{self.broker}'. Supported brokers: {', '.join(brokers)}."
        )

    tickers = supported_tickers()

    if self.ticker not in tickers:
        raise ValueError(
            f"Unsupported ticker '{self.ticker}'. "
            "Call supported_tickers() to see available tickers."
        )

    if self.year < 2025:
        raise ValueError("Year must be >= 2025.")
