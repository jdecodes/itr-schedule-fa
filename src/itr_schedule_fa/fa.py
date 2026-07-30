from __future__ import annotations

from pathlib import Path

import pandas as pd

from .calculator import (
    EnrichedHoldings,
    compute_enriched_holdings,
    dividend_period_table,
    gains_period_table,
    schedule_fa_report,
)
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
        self._enriched: EnrichedHoldings | None = None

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

    def generate(self) -> None:
        """
        Parses input files and computes enriched holdings ONCE.
        Call this before schedule_fa() / gains_table() / dividend_table().
        This is the expensive step (rate lookups, peak-value API calls).
        """
        parser = get_parser(self.broker)()

        holdings = parser.parse(
            owned=self._owned,
            sold_within_reporting_year=self._sold_within_reporting_year,
            sold_after_reporting_year=self._sold_after_reporting_year,
        )

        symbols = holdings.owned["Symbol"].dropna().str.upper().unique()

        if len(symbols) != 1:
            raise ValueError("The holdings file must contain exactly one stock symbol.")

        if symbols[0] != self.ticker:
            raise ValueError(
                f"Ticker mismatch. Expected '{self.ticker}', "
                f"but the holdings file contains '{symbols[0]}'."
            )

        self._enriched = compute_enriched_holdings(
            ticker=self.ticker,
            reporting_year=self.year,
            holdings=holdings,
        )

    def schedule_fa(self) -> pd.DataFrame:
        """The ITR Schedule FA sheet."""
        self._require_generated()
        return schedule_fa_report(self._enriched)

    def gains_table(self) -> pd.DataFrame:
        """LTCG/STCG x USD/INR, bucketed into the 5 reporting periods."""
        self._require_generated()
        return gains_period_table(
            self._enriched.sold_within_reporting_year,
            reporting_year=self.year,
        )

    def dividend_table(self) -> pd.DataFrame:
        """Dividends x USD/INR, bucketed into the 5 reporting periods."""
        self._require_generated()
        return dividend_period_table(
            self._enriched.dividend_ledger,
            reporting_year=self.year,
        )

    def _require_generated(self) -> None:
        if self._enriched is None:
            raise RuntimeError("Call generate() before requesting a report.")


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
