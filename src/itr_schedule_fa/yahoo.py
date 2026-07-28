from datetime import datetime, timedelta

import yfinance as yf


def get_yahoo_usdinr_rate(date: str) -> float:
    """
    Returns the Yahoo Finance USD/INR exchange rate for the given date.

    Parameters
    ----------
    date : str
        Date in YYYY-MM-DD format.

    Returns
    -------
    float
        USD/INR closing exchange rate.

    Raises
    ------
    ValueError
        If no exchange rate is available.
    """
    start = datetime.strptime(date, "%Y-%m-%d")
    end = start + timedelta(days=1)

    ticker = yf.Ticker("USDINR=X")
    df = ticker.history(
        start=start.strftime("%Y-%m-%d"),
        end=end.strftime("%Y-%m-%d"),
        auto_adjust=False,
    )

    return round(float(df["Close"].iloc[0]), 4)
