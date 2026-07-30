from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

from ..models import ParsedHoldings
from .base import BaseParser
from .schemas.etrade import (
    EXPECTED_HOLDINGS_COLUMNS,
    EXPECTED_GnL_COLUMNS,
)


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
        other_holdings = pd.DataFrame()
        owned_df, other_holdings = self._parse_(owned, owner_sheet=True)

        if sold_within_reporting_year:
            sold_df, _ = self._parse_(sold_within_reporting_year)
        else:
            sold_df = pd.DataFrame()

        if sold_after_reporting_year:
            sold_after_df, _ = self._parse_(sold_after_reporting_year)
        else:
            sold_after_df = pd.DataFrame()

        return ParsedHoldings(
            owned=owned_df,
            other_holdings=other_holdings,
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
        self._validate_other_holdings_schema(owned)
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
        # print(actual)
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
        # print(actual)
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

    def _validate_other_holdings_schema(self, file_path: str) -> None:
        pass
        # self._ensure_file_exists(file_path)

        # expected = EXPECTED_OTHER_HOLDINGS_COLUMNS

        # wb = load_workbook(file_path, read_only=True)

        # try:
        #     ws = wb["Other Holdings"]
        # except KeyError:
        #     wb.close()
        #     print(f"no other holding sheet")
        #     return
        #     #raise ValueError("Sheet 'Other Holdings' not found.")

        # actual = [cell.value for cell in next(ws.iter_rows(max_row=1))]
        # wb.close()

        # # ------------------------------------------------------------
        # # Missing / Extra columns
        # # ------------------------------------------------------------
        # missing = [col for col in expected if col not in actual]
        # extra = [col for col in actual if col not in expected]

        # if missing:
        #     raise ValueError(f"Missing columns: {len(missing)} : {missing}")

        # if extra:
        #     raise ValueError(f"Extra columns: {len(extra)} : {extra}")

        # # ------------------------------------------------------------
        # # Column order
        # # ------------------------------------------------------------
        # if actual != expected:
        #     print("\nColumn order mismatch:\n")

        #     for i, (exp, act) in enumerate(zip(expected, actual)):
        #         if exp != act:
        #             print(f"Column {i}")
        #             print(f"  Expected : {exp}")
        #             print(f"  Found    : {act}")
        #             print()

        #     raise ValueError("Column order does not match the expected schema.")

    def _parse_(self, file_path: str, owner_sheet=False) -> pd.DataFrame:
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

        other_holdings_df = None  # only can be found in owner sheet
        if owner_sheet:
            xls = pd.ExcelFile(file_path, engine="openpyxl")

            sheet_name = next(
                (s for s in xls.sheet_names if s.strip().lower().startswith("other holdings")),
                None,
            )

            if sheet_name is None:
                print("doesnt have other holdings ??")
            else:
                other_holdings_df = pd.read_excel(
                    xls,
                    sheet_name=sheet_name,
                    dtype=object,
                )
                print("Found other holdings in owner sheet")
        print(f"{file_path} loaded successfully ({len(df)} rows)")

        return df, other_holdings_df
