import logging
from datetime import date, datetime
from functools import lru_cache

import fa_inrdata_api as fainrapi
import pandas as pd
from sbi_tt_rates import get_rate

from .models import ParsedHoldings
from .reconstruct import reconstruct_fa
from .yahoo import get_yahoo_usdinr_rate

logger = logging.getLogger(__name__)


def _has_data(df: pd.DataFrame | None) -> bool:
    return df is not None and not df.empty


def generate_schedule_fa(
    holdings: ParsedHoldings,
    *,
    reporting_year: int,
    ticker: str,
) -> pd.DataFrame:
    """
    Generate Schedule FA rows from reconstructed holdings.

    Parameters
    ----------
    holdings
        Holdings reconstructed as of 31-Dec of the reporting year.
    reporting_year
        finanical year.
    ticker
        Stock ticker.
    owned: pd.DataFrame
    sold_within_reporting_year: pd.DataFrame
    sold_after_reporting_year: pd.DataFrame
    Returns
    -------
    pandas.DataFrame
        Schedule FA table.
    """

    xform_owned = transform_owned(holdings.owned, reporting_year=reporting_year)
    df1 = enrich_df(xform_owned, ticker=ticker, reporting_year=reporting_year)

    df2 = None
    if _has_data(holdings.sold_within_reporting_year):
        xform_sold_within_reporting_year = transform_gains(
            holdings.sold_within_reporting_year, reporting_year=reporting_year
        )
        df2 = enrich_df(
            xform_sold_within_reporting_year, ticker=ticker, reporting_year=reporting_year
        )

    df3 = None
    if _has_data(holdings.sold_after_reporting_year):
        xform_sold_after_reporting_year = transform_gains(
            holdings.sold_after_reporting_year, reporting_year=reporting_year
        )
        df3 = enrich_df(
            xform_sold_after_reporting_year, ticker=ticker, reporting_year=reporting_year
        )

    return reconstruct_fa(
        ticker=ticker,
        reporting_year=reporting_year,
        owned=df1,
        sold_in_reporting_year=df2,
        sold_after_reporting_year=df3,
    )


KEEP_COLUMNS = [
    "Date Acquired",
    "Vest Date",
    "Quantity",
    "Adjusted Cost Basis",
    "Date Sold",
    "Total Proceeds",
]


def transform_gains(
    df: pd.DataFrame,
    *,
    reporting_year: int,
) -> pd.DataFrame:
    """
    Parse the validated E*TRADE sell transactions.

    Returns:
        DataFrame with the columns required for holdings reconstruction.
    """

    # drop summary row
    df = df[df["Record Type"] != "Summary"].copy()
    sell_df = df[KEEP_COLUMNS].copy()

    sell_df.rename(
        columns={
            "Date Acquired": "acquired_date",
            "Vest Date": "vest_date",
            "Quantity": "quantity",
            "Adjusted Cost Basis": "acquisition_value",
            "Date Sold": "sell_date",
            "Total Proceeds": "sale_value",
        },
        inplace=True,
    )

    # -------------------------
    # Convert dates
    # -------------------------

    sell_df["acquired_date"] = pd.to_datetime(
        sell_df["acquired_date"],
        format="%m/%d/%Y",
        errors="raise",
    )

    current_year = reporting_year + 1

    entries_to_drop = sell_df[sell_df["acquired_date"].dt.year >= current_year]

    if not entries_to_drop.empty:
        logger.warning(
            "Dropping %d holdings acquired in %d or later.",
            len(entries_to_drop),
            current_year,
        )

        for _, row in entries_to_drop.iterrows():
            logger.warning(
                "  Acquired: %s | Qty: %s",
                row["acquired_date"].date(),
                row["quantity"],
            )

    sell_df = sell_df[sell_df["acquired_date"].dt.year < current_year].copy()

    sell_df["sell_date"] = pd.to_datetime(
        sell_df["sell_date"],
        format="%m/%d/%Y",
        errors="raise",
    )

    # Vest Date is blank for ESPP.
    sell_df["vest_date"] = pd.to_datetime(
        sell_df["vest_date"],
        format="%m/%d/%Y",
        errors="coerce",
    )

    # -------------------------
    # Convert numeric columns
    # -------------------------

    for column in ["quantity", "acquisition_value", "sale_value"]:
        sell_df[column] = (
            sell_df[column]
            .astype(str)
            .str.replace("$", "", regex=False)
            .str.replace(",", "", regex=False)
            .astype(float)
        )

    sell_df["quantity"] = sell_df["quantity"].astype(int)

    # -------------------------
    # Reporting year flag, may be optimized ??
    # -------------------------
    reporting_year_end = datetime(reporting_year, 12, 31)

    sell_df["sold_in_reporting_year"] = sell_df["sell_date"] <= reporting_year_end

    # Sale value is only relevant for the reporting year.
    sell_df.loc[
        ~sell_df["sold_in_reporting_year"],
        "sale_value",
    ] = pd.NA
    return sell_df


KEEP_COLUMNS_OWNED = [
    "Date Acquired",
    "Sellable Qty.",
    "Est. Cost Basis (per share):",
]


def transform_owned(
    df: pd.DataFrame,
    *,
    reporting_year: int,
) -> pd.DataFrame:
    holdings = df[KEEP_COLUMNS_OWNED].copy()

    holdings.rename(
        columns={
            "Date Acquired": "acquired_date",
            "Sellable Qty.": "quantity",
            "Est. Cost Basis (per share):": "cost_per_share",
        },
        inplace=True,
    )

    holdings["acquired_date"] = pd.to_datetime(
        holdings["acquired_date"],
        format="%d-%b-%Y",
        errors="raise",
    )

    current_year = reporting_year + 1

    entries_to_drop = holdings[holdings["acquired_date"].dt.year >= current_year]

    if not entries_to_drop.empty:
        logger.info(
            "Dropping %d holdings acquired in %d or later.",
            len(entries_to_drop),
            current_year,
        )

        for _, row in entries_to_drop.iterrows():
            logger.info(
                "  Acquired: %s | Qty: %s | Cost/Share: %.2f",
                row["acquired_date"].date(),
                row["quantity"],
                row["cost_per_share"],
            )

    holdings = holdings[holdings["acquired_date"].dt.year < current_year].copy()

    holdings["acquisition_value"] = holdings["quantity"] * holdings["cost_per_share"]

    # Keep schema aligned with transformed gains.
    holdings["vest_date"] = holdings["acquired_date"]
    holdings["sell_date"] = pd.NaT
    holdings["sale_value"] = pd.NA
    holdings["sold_in_reporting_year"] = False

    holdings = holdings[
        [
            "acquired_date",
            "vest_date",
            "quantity",
            "acquisition_value",
            "sell_date",
            "sale_value",
            "sold_in_reporting_year",
        ]
    ]

    return holdings


def enrich_df(
    df: pd.DataFrame,
    *,
    ticker: str,
    reporting_year: int,
) -> pd.DataFrame:
    """
    Enrich transformed holdings with calculated Schedule FA values.

    Adds the following columns:
        - initial_inr_value
        - peak_value
        - closing_balance
        - total_value_paid
        - total_sale_value
    """
    dividends = _get_dividends(ticker, reporting_year)
    result = df.copy()

    result["initial_inr_value"] = 0.0
    result["peak_value"] = 0.0
    result["closing_balance"] = 0.0
    result["total_value_paid"] = 0.0
    result["total_sale_value"] = 0.0

    year_start = pd.Timestamp(reporting_year, 1, 1)
    year_end = pd.Timestamp(reporting_year, 12, 31)

    # Same for every unsold holding.
    year_end_value = fainrapi.value_at_year_end(
        ticker,
        reporting_year,
    )

    for idx, row in result.iterrows():
        # --------------------------------------------------
        # Initial INR value
        # --------------------------------------------------
        acquisition_rate = 1.0
        try:
            acquisition_rate = get_rate(
                row["acquired_date"].strftime("%Y-%m-%d"),
                currency="USD",
                rate_type="tt_buy",
            ).rate
        except ValueError:
            acquisition_rate = get_yahoo_usdinr_rate(row["acquired_date"].strftime("%Y-%m-%d"))

            logger.warning(
                "Falling back to Yahoo Finance for acquisition date %s "
                "(USD/INR=%.3f) because SBI TT rate is unavailable.",
                {row["acquired_date"].strftime("%Y-%m-%d")},
                acquisition_rate,
            )

        result.at[idx, "initial_inr_value"] = row["acquisition_value"] * acquisition_rate

        # --------------------------------------------------
        # Peak value
        # --------------------------------------------------

        start_date = max(
            row["acquired_date"],
            year_start,
        )

        if row["sold_in_reporting_year"]:
            end_date = row["sell_date"]
        else:
            end_date = year_end

        peak = fainrapi.max_value(
            ticker,
            reporting_year,
            start_date=start_date.strftime("%Y-%m-%d"),
            end_date=end_date.strftime("%Y-%m-%d"),
        )

        result.at[idx, "peak_value"] = peak.close_inr * row["quantity"]

        # --------------------------------------------------
        # Closing balance
        # --------------------------------------------------

        if row["sold_in_reporting_year"]:
            result.at[idx, "closing_balance"] = 0.0
        else:
            result.at[idx, "closing_balance"] = year_end_value.close_inr * row["quantity"]

        # --------------------------------------------------
        # Total value paid ie Dividends
        # --------------------------------------------------

        result.at[idx, "total_value_paid"] = 0.0
        dividend_usd = 0.0
        dividend_inr = 0.0

        for dividend in dividends:
            if _held_on_record_date(row, dividend.record_date):
                dividend_usd += dividend.dividend_per_share * row["quantity"]
                dividend_inr += dividend.dividend_per_share_inr * row["quantity"]

        result.at[idx, "dividend_in_usd"] = dividend_usd
        result.at[idx, "dividend_in_inr"] = dividend_inr
        result.at[idx, "total_value_paid"] = dividend_inr
        # --------------------------------------------------
        # Total sale proceeds
        # --------------------------------------------------

        if row["sold_in_reporting_year"]:
            sale_rate = get_rate(
                row["sell_date"].strftime("%Y-%m-%d"),
                currency="USD",
                rate_type="tt_buy",
            ).rate

            result.at[idx, "total_sale_value"] = row["sale_value"] * sale_rate

    return result


@lru_cache(maxsize=None)
def _get_dividends(ticker: str, reporting_year: int):
    """
    Return all dividends for a ticker/year.

    Cached so repeated calls don't hit the underlying API.
    """
    return tuple(fainrapi.dividends(ticker, reporting_year))


def _held_on_record_date(row: pd.Series, record_date: date) -> bool:
    acquired = row["acquired_date"].date()

    if acquired > record_date:
        return False

    if not row["sold_in_reporting_year"]:
        return True

    return row["sell_date"].date() > record_date
