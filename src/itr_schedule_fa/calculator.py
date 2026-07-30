import logging
from dataclasses import dataclass
from datetime import date, datetime
from functools import lru_cache

import fa_inrdata_api as fainrapi
import numpy as np
import pandas as pd
from sbi_tt_rates import get_rate

from .models import ParsedHoldings
from .reconstruct import reconstruct_fa
from .yahoo import get_yahoo_usdinr_rate

logger = logging.getLogger(__name__)


def _has_data(df: pd.DataFrame | None) -> bool:
    return df is not None and not df.empty


@dataclass
class EnrichedHoldings:
    owned: pd.DataFrame
    sold_within_reporting_year: pd.DataFrame | None
    sold_after_reporting_year: pd.DataFrame | None
    other_holdings: pd.DataFrame | None
    dividend_ledger: pd.DataFrame  # dividend ??
    ticker: str
    reporting_year: int


def compute_enriched_holdings(
    holdings: ParsedHoldings,
    *,
    reporting_year: int,
    ticker: str,
) -> EnrichedHoldings:
    """
    Transform + enrich holdings ONCE. This is the expensive step
    (rate lookups, peak-value API calls). All reports (Schedule FA,
    gains table, dividend table) are built from this single result
    via schedule_fa_report() / gains_period_table() / dividend_period_table().

    Parameters
    ----------
    holdings
        Parsed holdings (owned / sold_within_reporting_year / sold_after_reporting_year).
    reporting_year
        Financial year.
    ticker
        Stock ticker.

    Returns
    -------
    EnrichedHoldings
    """

    xform_owned = transform_owned(holdings.owned, reporting_year=reporting_year)
    df1, div_ledger_own = enrich_df(xform_owned, ticker=ticker, reporting_year=reporting_year)

    div_ledgers = [div_ledger_own]

    df_others = None
    if _has_data(holdings.other_holdings):
        xform_other_holdings = transform_other_holdings(
            holdings.other_holdings, reporting_year=reporting_year, ticker=ticker
        )
        df_others, div_ledger_others = enrich_df(
            xform_other_holdings, ticker=ticker, reporting_year=reporting_year
        )
        div_ledgers.append(div_ledger_others)

    df2 = None
    if _has_data(holdings.sold_within_reporting_year):
        xform_sold_within_reporting_year = transform_gains(
            holdings.sold_within_reporting_year, reporting_year=reporting_year
        )
        df2, div_ledger_sold_in_with = enrich_df(
            xform_sold_within_reporting_year, ticker=ticker, reporting_year=reporting_year
        )
        div_ledgers.append(div_ledger_sold_in_with)

    df3 = None
    if _has_data(holdings.sold_after_reporting_year):
        xform_sold_after_reporting_year = transform_gains(
            holdings.sold_after_reporting_year, reporting_year=reporting_year
        )
        df3, div_ledger_sold_after = enrich_df(
            xform_sold_after_reporting_year, ticker=ticker, reporting_year=reporting_year
        )
        div_ledgers.append(div_ledger_sold_after)

    dividend_ledger = pd.concat(div_ledgers, ignore_index=True)

    return EnrichedHoldings(
        owned=df1,
        sold_within_reporting_year=df2,
        sold_after_reporting_year=df3,
        other_holdings=df_others,
        dividend_ledger=dividend_ledger,
        ticker=ticker,
        reporting_year=reporting_year,
    )


def schedule_fa_report(enriched: EnrichedHoldings) -> pd.DataFrame:
    """The ITR Schedule FA sheet, built from already-enriched holdings."""
    return reconstruct_fa(
        ticker=enriched.ticker,
        reporting_year=enriched.reporting_year,
        owned=enriched.owned,
        sold_in_reporting_year=enriched.sold_within_reporting_year,
        sold_after_reporting_year=enriched.sold_after_reporting_year,
        other_holdings=enriched.other_holdings,
    )


def generate_schedule_fa(
    holdings: ParsedHoldings,
    *,
    reporting_year: int,
    ticker: str,
) -> pd.DataFrame:
    """
    Generate Schedule FA rows from reconstructed holdings.

    Kept for backward compatibility with existing callers. New code should
    call compute_enriched_holdings() once and then schedule_fa_report() /
    gains_period_table() / dividend_period_table(), so the expensive
    enrichment step (rate lookups, peak-value API calls) isn't repeated
    per-report.
    """
    enriched = compute_enriched_holdings(holdings, reporting_year=reporting_year, ticker=ticker)
    return schedule_fa_report(enriched)


KEEP_COLUMNS = [
    "Date Acquired",
    "Vest Date",
    "Quantity",
    "Adjusted Cost Basis",
    "Date Sold",
    "Total Proceeds",
    "Capital Gains Status",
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
            "Capital Gains Status": "gain_status_broker",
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
    ] = np.nan

    # -------------------------
    # Gain type (Indian tax rule, independent of broker label)
    # -------------------------
    sell_df["gain_type"] = _compute_gain_type(sell_df["acquired_date"], sell_df["sell_date"])

    sell_df["gain_status_broker"] = sell_df["gain_status_broker"].astype("string")
    sell_df["gain_type"] = sell_df["gain_type"].astype("string")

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
        logger.warning(
            "Dropping %d holdings acquired in %d or later.",
            len(entries_to_drop),
            current_year,
        )

        for _, row in entries_to_drop.iterrows():
            logger.warning(
                "  Acquired: %s | Qty: %s | Cost/Share: %.2f",
                row["acquired_date"].date(),
                row["quantity"],
                row["cost_per_share"],
            )

    holdings = holdings[holdings["acquired_date"].dt.year < current_year].copy()

    # Normalize numeric columns to match transform_gains()
    holdings["quantity"] = (
        holdings["quantity"].astype(str).str.replace(",", "", regex=False).astype("int64")
    )

    holdings["cost_per_share"] = (
        holdings["cost_per_share"]
        .astype(str)
        .str.replace("$", "", regex=False)
        .str.replace(",", "", regex=False)
        .astype("float64")
    )

    holdings["acquisition_value"] = holdings["quantity"] * holdings["cost_per_share"]

    # Keep schema aligned with transformed gains.
    holdings["vest_date"] = holdings["acquired_date"]
    holdings["sell_date"] = pd.NaT
    holdings["sale_value"] = pd.Series(
        np.nan,
        index=holdings.index,
        dtype="float64",
    )
    holdings["sold_in_reporting_year"] = False
    holdings["gain_status_broker"] = pd.Series(
        pd.NA,
        index=holdings.index,
        dtype="string",
    )

    holdings["gain_type"] = pd.Series(
        pd.NA,
        index=holdings.index,
        dtype="string",
    )

    holdings = holdings[
        [
            "acquired_date",
            "vest_date",
            "quantity",
            "acquisition_value",
            "sell_date",
            "sale_value",
            "sold_in_reporting_year",
            "gain_status_broker",
            "gain_type",
        ]
    ]

    return holdings


KEEP_COLUMNS_OTHER_HOLDINGS = [
    "Date Acquired",
    "Quantity",
]


def transform_other_holdings(
    df: pd.DataFrame,
    *,
    reporting_year: int,
    ticker: str,
) -> pd.DataFrame:
    holdings = df[KEEP_COLUMNS_OTHER_HOLDINGS].copy()

    holdings.rename(
        columns={
            "Date Acquired": "acquired_date",
            "Quantity": "quantity",
        },
        inplace=True,
    )

    holdings["acquired_date"] = pd.to_datetime(
        holdings["acquired_date"],
        errors="raise",
    )
    current_year = reporting_year + 1

    entries_to_drop = holdings[holdings["acquired_date"].dt.year >= current_year]

    if not entries_to_drop.empty:
        logger.warning(
            "Dropping %d holdings acquired in %d or later.",
            len(entries_to_drop),
            current_year,
        )

        for _, row in entries_to_drop.iterrows():
            logger.warning(
                "  Acquired: %s | Qty: %s | Cost/Share: %.2f",
                row["acquired_date"].date(),
                row["quantity"],
                row["cost_per_share"],
            )

    holdings = holdings[holdings["acquired_date"].dt.year < current_year].copy()

    # Normalize numeric columns to match transform_gains()
    holdings["quantity"] = (
        holdings["quantity"].astype(str).str.replace(",", "", regex=False).astype("float64")
    )

    def get_cost_per_share(row):
        date_str = row["acquired_date"].strftime("%Y-%m-%d")

        try:
            return fainrapi.value_on_date(ticker, date_str).close
        except Exception as e:
            logger.warning(
                "Unable to fetch price for ticker=%s on %s. Using 0. Error: %s",
                ticker,
                date_str,
                e,
            )
            return 0.0

    holdings["cost_per_share"] = holdings.apply(
        get_cost_per_share,
        axis=1,
    )

    holdings["acquisition_value"] = holdings["quantity"] * holdings["cost_per_share"]

    # Keep schema aligned with transformed gains.
    holdings["vest_date"] = holdings["acquired_date"]
    holdings["sell_date"] = pd.NaT
    holdings["sale_value"] = pd.Series(
        np.nan,
        index=holdings.index,
        dtype="float64",
    )
    holdings["sold_in_reporting_year"] = False
    holdings["gain_status_broker"] = pd.Series(
        pd.NA,
        index=holdings.index,
        dtype="string",
    )

    holdings["gain_type"] = pd.Series(
        pd.NA,
        index=holdings.index,
        dtype="string",
    )

    holdings = holdings[
        [
            "acquired_date",
            "vest_date",
            "quantity",
            "acquisition_value",
            "sell_date",
            "sale_value",
            "sold_in_reporting_year",
            "gain_status_broker",
            "gain_type",
        ]
    ]

    return holdings


def enrich_df(
    df: pd.DataFrame,
    *,
    ticker: str,
    reporting_year: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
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

    ledger_rows = []  # <-- for dividends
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
                usd = dividend.dividend_per_share * row["quantity"]
                inr = dividend.dividend_per_share_inr * row["quantity"]
                dividend_usd += usd
                dividend_inr += inr
                # one ledger row per (holding, dividend event) - needed for
                # period-bucketed dividend reports, since dividend_usd/inr
                # above only keep the yearly SUM per holding.
                ledger_rows.append(
                    {
                        "holding_idx": idx,
                        "record_date": dividend.record_date,
                        "dividend_usd": usd,
                        "dividend_inr": inr,
                    }
                )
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

    dividend_ledger = pd.DataFrame(
        ledger_rows, columns=["holding_idx", "record_date", "dividend_usd", "dividend_inr"]
    )

    return result, dividend_ledger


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


def _compute_gain_type(acquired_date: pd.Series, reference_date: pd.Series) -> pd.Series:
    """
    Indian tax treatment for foreign shares: LTCG threshold is 24 months,
    not the US 12-month rule. Compares reference_date against a calendar-month
    offset (not a fixed day count) to avoid boundary drift.
    """
    threshold_date = acquired_date + pd.DateOffset(months=24)
    return pd.Series(
        np.where(reference_date >= threshold_date, "Long", "Short"),
        index=acquired_date.index,
    )


def period_boundaries(reporting_year: int) -> list[tuple[str, pd.Timestamp, pd.Timestamp]]:
    """
    Returns the 5 reporting periods as (label, start, end) tuples.
    Boundaries are inclusive on both ends.
    """
    y = reporting_year
    return [
        ("upto 15/06", pd.Timestamp(y, 1, 1), pd.Timestamp(y, 6, 15)),
        ("16/06 to 15/09", pd.Timestamp(y, 6, 16), pd.Timestamp(y, 9, 15)),
        ("16/09 to 15/12", pd.Timestamp(y, 9, 16), pd.Timestamp(y, 12, 15)),
        ("16/12 to 15/03", pd.Timestamp(y, 12, 16), pd.Timestamp(y + 1, 3, 15)),
        ("16/03 to 31/03", pd.Timestamp(y + 1, 3, 16), pd.Timestamp(y + 1, 3, 31)),
    ]


def assign_period(dates: pd.Series, reporting_year: int) -> pd.Series:
    """
    Maps each date in `dates` to one of the 5 period labels.
    """
    boundaries = period_boundaries(reporting_year)
    result = pd.Series(pd.NA, index=dates.index, dtype="object")

    for label, start, end in boundaries:
        mask = (dates >= start) & (dates <= end)
        result[mask] = label

    return result


def gains_period_table(sold_within_df: pd.DataFrame | None, *, reporting_year: int) -> pd.DataFrame:
    """
    LTCG/STCG x USD/INR, bucketed into the 5 reporting periods.
    Input: sold_within_reporting_year only (the only sheet with realized
    gains for this reporting year).
    """
    period_labels = [label for label, _, _ in period_boundaries(reporting_year)]

    if sold_within_df is None or sold_within_df.empty:
        empty = pd.DataFrame(
            0.0,
            index=pd.MultiIndex.from_tuples(
                [
                    ("ltcg", "usd"),
                    ("ltcg", "inr"),
                    ("stcg", "usd"),
                    ("stcg", "inr"),
                    ("total pnl", "usd"),
                    ("total pnl", "inr"),
                ],
                names=["category", "currency"],
            ),
            columns=period_labels,
        )
        empty["total"] = 0.0
        return empty

    gains = sold_within_df.copy()
    gains["period"] = assign_period(gains["sell_date"], reporting_year)
    gains["gain_inr"] = gains["total_sale_value"] - gains["initial_inr_value"]
    gains["gain_usd"] = gains["sale_value"] - gains["acquisition_value"]

    def _bucket(gain_type: str, col: str) -> pd.Series:
        subset = gains[gains["gain_type"] == gain_type]
        return subset.groupby("period")[col].sum().reindex(period_labels, fill_value=0.0)

    rows = {
        ("ltcg", "usd"): _bucket("Long", "gain_usd"),
        ("ltcg", "inr"): _bucket("Long", "gain_inr"),
        ("stcg", "usd"): _bucket("Short", "gain_usd"),
        ("stcg", "inr"): _bucket("Short", "gain_inr"),
    }

    table = pd.DataFrame(rows).T
    table.columns.name = None
    table.index = pd.MultiIndex.from_tuples(table.index, names=["category", "currency"])

    # Total PnL = ltcg + stcg, per currency, across all periods.
    total_pnl_usd = table.loc[("ltcg", "usd")] + table.loc[("stcg", "usd")]
    total_pnl_inr = table.loc[("ltcg", "inr")] + table.loc[("stcg", "inr")]
    total_pnl_usd.name = ("total pnl", "usd")
    total_pnl_inr.name = ("total pnl", "inr")

    table = pd.concat([table, total_pnl_usd.to_frame().T, total_pnl_inr.to_frame().T])
    table.index = pd.MultiIndex.from_tuples(table.index, names=["category", "currency"])

    table["total"] = table.sum(axis=1)
    return table


def dividend_period_table(dividend_ledger: pd.DataFrame, *, reporting_year: int) -> pd.DataFrame:
    """
    Dividends x USD/INR, bucketed into the 5 reporting periods.
    Input: ledger concatenated across owned + sold_within + sold_after.
    Eligibility for each dividend is decided by _held_on_record_date
    (acquired_date/sell_date vs record_date), not by which of the 3
    input sheets a holding came from - a holding later sold in
    sold_after_reporting_year may still have earned an earlier dividend,
    so all three sheets' contributions must be included here.
    """
    period_labels = [label for label, _, _ in period_boundaries(reporting_year)]

    if dividend_ledger is None or dividend_ledger.empty:
        empty = pd.DataFrame(
            0.0,
            index=pd.MultiIndex.from_tuples(
                [("dividend", "usd"), ("dividend", "inr")],
                names=["category", "currency"],
            ),
            columns=period_labels,
        )
        empty["total"] = 0.0
        return empty

    div = dividend_ledger.copy()
    # record_date may come back as datetime.date from fainrapi.dividends,
    # not pd.Timestamp - coerce so comparisons in assign_period work correctly.
    div["record_date"] = pd.to_datetime(div["record_date"])
    div["period"] = assign_period(div["record_date"], reporting_year)

    rows = {
        ("dividend", "usd"): div.groupby("period")["dividend_usd"]
        .sum()
        .reindex(period_labels, fill_value=0.0),
        ("dividend", "inr"): div.groupby("period")["dividend_inr"]
        .sum()
        .reindex(period_labels, fill_value=0.0),
    }

    table = pd.DataFrame(rows).T
    table.columns.name = None
    table.index = pd.MultiIndex.from_tuples(table.index, names=["category", "currency"])
    table["total"] = table.sum(axis=1)
    return table
