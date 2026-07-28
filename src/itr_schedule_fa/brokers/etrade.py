from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

from ..models import ParsedHoldings
from .base import BaseParser
from .schemas.etrade import EXPECTED_HOLDINGS_COLUMNS, EXPECTED_GnL_COLUMNS


class ETradeParser(BaseParser):
    def parse(
        self,
        *,
        owned: str,
        sold_within_reporting_year: str | None = None,
        sold_after_reporting_year: str | None = None,
    ) -> ParsedHoldings:

        self.validate(
            owned=owned,
            sold_within_reporting_year=sold_within_reporting_year,
            sold_after_reporting_year=sold_after_reporting_year,
        )

        owned_df = self._parse_(owned)

        if sold_within_reporting_year:
            sold_df = self._parse_(sold_within_reporting_year)
        else:
            sold_df = pd.DataFrame()

        if sold_after_reporting_year:
            sold_after_df = self._parse_(sold_after_reporting_year)
        else:
            sold_after_df = pd.DataFrame()

        return ParsedHoldings(
            owned=owned_df,
            sold_within_reporting_year=sold_df,
            sold_after_reporting_year=sold_after_df,
        )

    def validate(
        self,
        *,
        owned: str,
        sold_within_reporting_year: str | None = None,
        sold_after_reporting_year: str | None = None,
    ) -> None:
        self._validate_holdings_schema(owned)

        if sold_within_reporting_year:
            self._validate_gnl_schema(sold_within_reporting_year)

        if sold_after_reporting_year:
            self._validate_gnl_schema(sold_after_reporting_year)

    @staticmethod
    def _ensure_file_exists(path: str) -> None:
        if not Path(path).exists():
            raise FileNotFoundError(path)

    def _validate_holdings_schema(self, file_path: str) -> None:
        self._ensure_file_exists(file_path)

        """
        Validate the Holdings Excel schema.

        Checks:
            1. Missing columns
            2. Extra columns
            3. Column order
        """

        expected = EXPECTED_HOLDINGS_COLUMNS

        # Read original Excel headers (without pandas renaming duplicates)
        wb = load_workbook(file_path, read_only=True)
        ws = wb.active

        actual = [cell.value for cell in next(ws.iter_rows(max_row=1))]
        print(actual)
        wb.close()
        # ------------------------------------------------------------
        # Missing / Extra columns
        # ------------------------------------------------------------
        missing = [col for col in expected if col not in actual]
        extra = [col for col in actual if col not in expected]

        if missing:
            raise ValueError(f"Missing columns: {len(missing)} : {missing} ")

        if extra:
            raise ValueError(f"Extra columns:{len(extra)} {extra}")

        # ------------------------------------------------------------
        # Column order
        # ------------------------------------------------------------
        if actual != expected:
            print("\nColumn order mismatch:\n")

            for i, (exp, act) in enumerate(zip(expected, actual)):
                if exp != act:
                    print(f"Column {i}")
                    print(f"  Expected : {exp}")
                    print(f"  Found    : {act}")
                    print()

            raise ValueError("Column order does not match the expected schema.")

    def _validate_gnl_schema(self, file_path: str) -> None:
        self._ensure_file_exists(file_path)
        """
        Validate the Holdings Excel schema.

        Checks:
            1. Missing columns
            2. Extra columns
            3. Column order
        """

        expected = EXPECTED_GnL_COLUMNS

        # Read original Excel headers (without pandas renaming duplicates)
        wb = load_workbook(file_path, read_only=True)
        ws = wb.active

        actual = [cell.value for cell in next(ws.iter_rows(max_row=1))]
        print(actual)
        wb.close()
        # ------------------------------------------------------------
        # Missing / Extra columns
        # ------------------------------------------------------------
        missing = [col for col in expected if col not in actual]
        extra = [col for col in actual if col not in expected]

        if missing:
            raise ValueError(f"Missing columns: {len(missing)} : {missing} ")

        if extra:
            raise ValueError(f"Extra columns:{len(extra)} {extra}")

        # ------------------------------------------------------------
        # Column order
        # ------------------------------------------------------------
        if actual != expected:
            print("\nColumn order mismatch:\n")

            for i, (exp, act) in enumerate(zip(expected, actual)):
                if exp != act:
                    print(f"Column {i}")
                    print(f"  Expected : {exp}")
                    print(f"  Found    : {act}")
                    print()

            raise ValueError("Column order does not match the expected schema.")

    def _parse_(self, file_path: str) -> pd.DataFrame:
        # Paste your existing parse_current_owned notebook code here
        """
        Load and validate the E*TRADE Holdings Excel file.
        """

        file_path = Path(file_path)

        if not file_path.exists():
            raise FileNotFoundError(file_path)

        # validate_schema(file_path)

        df = pd.read_excel(
            file_path,
            engine="openpyxl",
            dtype=object,
        )

        print(f"{file_path} loaded successfully ({len(df)} rows)")

        return df
