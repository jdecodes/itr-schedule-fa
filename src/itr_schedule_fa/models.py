from dataclasses import dataclass

import pandas as pd


@dataclass(slots=True)
class ParsedHoldings:
    owned: pd.DataFrame
    sold_within_reporting_year: pd.DataFrame
    sold_after_reporting_year: pd.DataFrame
    other_holdings: pd.DataFrame
