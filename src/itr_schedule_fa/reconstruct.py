import logging

import fa_inrdata_api as fa
import pandas as pd

logger = logging.getLogger(__name__)

ITR_SCHEDULE_FA_COLUMNS = [
    "Country/Region name",
    "Country Name and Code",
    "Name of entity",
    "Address of entity",
    "ZIP Code",
    "Nature of entity",
    "Date of acquiring the interest",
    "Initial value of the investment",
    "Peak value of investment during the Period",
    "Closing balance",
    "Total gross amount paid/credited with respect to the holding during the period",
    "Total gross proceeds from sale or redemption of investment during the period",
]


def reconstruct_fa(
    *,
    ticker: str,
    reporting_year: int,
    owned: pd.DataFrame,
    sold_in_reporting_year: pd.DataFrame | None,
    sold_after_reporting_year: pd.DataFrame | None,
    other_holdings: pd.DataFrame | None,
) -> pd.DataFrame:
    """
    Reconstruct the final Schedule FA DataFrame in the exact
    format expected by the Income Tax portal.
    """

    info = fa.ticker_metadata(ticker)

    parts = [
        df
        for df in (owned, sold_in_reporting_year, sold_after_reporting_year, other_holdings)
        if df is not None and not df.empty
    ]

    if not parts:
        return pd.DataFrame(columns=ITR_SCHEDULE_FA_COLUMNS)

    df = pd.concat(parts, ignore_index=True)
    # .sort_values("acquired_date")

    result = pd.DataFrame(index=df.index, columns=ITR_SCHEDULE_FA_COLUMNS)

    result["Country/Region name"] = info.country
    result["Country Name and Code"] = 2
    result["Name of entity"] = info.name
    result["Address of entity"] = info.address
    result["ZIP Code"] = info.zip
    result["Nature of entity"] = "Company"

    result["Date of acquiring the interest"] = df["acquired_date"].dt.strftime("%Y-%m-%d")

    result["Initial value of the investment"] = df["initial_inr_value"].astype(int)
    result["Peak value of investment during the Period"] = df["peak_value"].astype(int)
    result["Closing balance"] = df["closing_balance"].astype(int)

    result["Total gross amount paid/credited with respect to the holding during the period"] = (
        df["total_value_paid"].round().astype(int)
    )

    result["Total gross proceeds from sale or redemption of investment during the period"] = df[
        "total_sale_value"
    ].astype(int)

    total_dividend_usd = df["dividend_in_usd"].sum()
    total_dividend_inr = df["total_value_paid"].sum()
    logger.warning("Dividend (USD): %.2f : (INR) %.2f", total_dividend_usd, total_dividend_inr)

    return result
