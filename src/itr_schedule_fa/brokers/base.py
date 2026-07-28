from abc import ABC, abstractmethod

from ..models import ParsedHoldings


class BaseParser(ABC):
    """
    Base class for all broker parsers.

    A parser is responsible for reading broker-specific reports,
    validating them, and returning normalized pandas DataFrames.
    """

    @abstractmethod
    def parse(
        self,
        *,
        owned: str,
        sold_within_reporting_year: str,
        sold_after_reporting_year: str,
    ) -> ParsedHoldings:
        """
        Parse broker reports.

        Parameters
        ----------
        owned
            Holdings report as of today.

        sold_within_reporting_year
            Transactions sold during the reporting year.

        sold_after_reporting_year
            Transactions sold after the reporting year.

        Returns
        -------
        tuple
            (
                owned_df,
                sold_within_df,
                sold_after_df,
            )

        All returned DataFrames must follow the library's normalized schema.
        """
        raise NotImplementedError

    @abstractmethod
    def validate(self) -> None:
        """
        Validate that all required columns are present.

        Raises
        ------
        ValueError
            If the report format is invalid.
        """
        raise NotImplementedError
