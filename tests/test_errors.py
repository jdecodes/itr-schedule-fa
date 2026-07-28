import pytest
from utils import (
    add_extra_column,
    copy_sample,
    corrupt_file,
    remove_column,
    reorder_columns,
    truncate_file,
)

from itr_schedule_fa import ScheduleFA

# --------------------------------------------------------------------
# API misuse
# --------------------------------------------------------------------


def test_generate_without_set_data():
    fa = ScheduleFA(
        ticker="QCOM",
        year=2025,
        broker="etrade",
    )

    with pytest.raises(Exception):
        fa.generate()


def test_unsupported_broker():
    with pytest.raises(ValueError):
        ScheduleFA(
            ticker="QCOM",
            year=2025,
            broker="dummy",
        )


# --------------------------------------------------------------------
# Missing files
# --------------------------------------------------------------------


def test_missing_holdings_file(tmp_path):
    gnl2025 = copy_sample(tmp_path, "gnl_2025.xlsx")
    gnl2026 = copy_sample(tmp_path, "gnl_2026.xlsx")

    fa = ScheduleFA("QCOM", 2025, "etrade")
    fa.set_data(
        owned=tmp_path / "missing.xlsx",
        sold_within_reporting_year=gnl2025,
        sold_after_reporting_year=gnl2026,
    )

    with pytest.raises(FileNotFoundError):
        fa.generate()


def test_missing_gnl_2025_file(tmp_path):
    holdings = copy_sample(tmp_path, "holdings.xlsx")
    gnl2026 = copy_sample(tmp_path, "gnl_2026.xlsx")

    fa = ScheduleFA("QCOM", 2025, "etrade")
    fa.set_data(
        owned=holdings,
        sold_within_reporting_year=tmp_path / "missing.xlsx",
        sold_after_reporting_year=gnl2026,
    )

    with pytest.raises(FileNotFoundError):
        fa.generate()


def test_missing_gnl_2026_file(tmp_path):
    holdings = copy_sample(tmp_path, "holdings.xlsx")
    gnl2025 = copy_sample(tmp_path, "gnl_2025.xlsx")

    fa = ScheduleFA("QCOM", 2025, "etrade")
    fa.set_data(
        owned=holdings,
        sold_within_reporting_year=gnl2025,
        sold_after_reporting_year=tmp_path / "missing.xlsx",
    )

    with pytest.raises(FileNotFoundError):
        fa.generate()


# --------------------------------------------------------------------
# Holdings validation
# --------------------------------------------------------------------


def test_holdings_missing_column(tmp_path):
    holdings = copy_sample(tmp_path, "holdings.xlsx")
    gnl2025 = copy_sample(tmp_path, "gnl_2025.xlsx")
    gnl2026 = copy_sample(tmp_path, "gnl_2026.xlsx")

    remove_column(holdings, "Sellable Qty.")

    fa = ScheduleFA("QCOM", 2025, "etrade")
    fa.set_data(
        owned=holdings,
        sold_within_reporting_year=gnl2025,
        sold_after_reporting_year=gnl2026,
    )

    with pytest.raises(ValueError):
        fa.generate()


def test_holdings_extra_column(tmp_path):
    holdings = copy_sample(tmp_path, "holdings.xlsx")
    gnl2025 = copy_sample(tmp_path, "gnl_2025.xlsx")
    gnl2026 = copy_sample(tmp_path, "gnl_2026.xlsx")

    add_extra_column(holdings)

    fa = ScheduleFA("QCOM", 2025, "etrade")
    fa.set_data(
        owned=holdings,
        sold_within_reporting_year=gnl2025,
        sold_after_reporting_year=gnl2026,
    )

    with pytest.raises(ValueError):
        fa.generate()


def test_holdings_column_order(tmp_path):
    holdings = copy_sample(tmp_path, "holdings.xlsx")
    gnl2025 = copy_sample(tmp_path, "gnl_2025.xlsx")
    gnl2026 = copy_sample(tmp_path, "gnl_2026.xlsx")

    reorder_columns(
        holdings,
        "Date Acquired",
        "Sellable Qty.",
    )

    fa = ScheduleFA("QCOM", 2025, "etrade")
    fa.set_data(
        owned=holdings,
        sold_within_reporting_year=gnl2025,
        sold_after_reporting_year=gnl2026,
    )

    with pytest.raises(ValueError):
        fa.generate()


# --------------------------------------------------------------------
# GNL 2025 validation
# --------------------------------------------------------------------


def test_gnl2025_missing_column(tmp_path):
    holdings = copy_sample(tmp_path, "holdings.xlsx")
    gnl2025 = copy_sample(tmp_path, "gnl_2025.xlsx")
    gnl2026 = copy_sample(tmp_path, "gnl_2026.xlsx")

    remove_column(gnl2025, "Quantity")

    fa = ScheduleFA("QCOM", 2025, "etrade")
    fa.set_data(
        owned=holdings,
        sold_within_reporting_year=gnl2025,
        sold_after_reporting_year=gnl2026,
    )

    with pytest.raises(ValueError):
        fa.generate()


def test_gnl2025_extra_column(tmp_path):
    holdings = copy_sample(tmp_path, "holdings.xlsx")
    gnl2025 = copy_sample(tmp_path, "gnl_2025.xlsx")
    gnl2026 = copy_sample(tmp_path, "gnl_2026.xlsx")

    add_extra_column(gnl2025)

    fa = ScheduleFA("QCOM", 2025, "etrade")
    fa.set_data(
        owned=holdings,
        sold_within_reporting_year=gnl2025,
        sold_after_reporting_year=gnl2026,
    )

    with pytest.raises(ValueError):
        fa.generate()


def test_gnl2025_column_order(tmp_path):
    holdings = copy_sample(tmp_path, "holdings.xlsx")
    gnl2025 = copy_sample(tmp_path, "gnl_2025.xlsx")
    gnl2026 = copy_sample(tmp_path, "gnl_2026.xlsx")

    reorder_columns(
        gnl2025,
        "Date Sold",
        "Quantity",
    )

    fa = ScheduleFA("QCOM", 2025, "etrade")
    fa.set_data(
        owned=holdings,
        sold_within_reporting_year=gnl2025,
        sold_after_reporting_year=gnl2026,
    )

    with pytest.raises(ValueError):
        fa.generate()


# --------------------------------------------------------------------
# GNL 2026 validation
# --------------------------------------------------------------------


def test_gnl2026_missing_column(tmp_path):
    holdings = copy_sample(tmp_path, "holdings.xlsx")
    gnl2025 = copy_sample(tmp_path, "gnl_2025.xlsx")
    gnl2026 = copy_sample(tmp_path, "gnl_2026.xlsx")

    remove_column(gnl2026, "Quantity")

    fa = ScheduleFA("QCOM", 2025, "etrade")
    fa.set_data(
        owned=holdings,
        sold_within_reporting_year=gnl2025,
        sold_after_reporting_year=gnl2026,
    )

    with pytest.raises(ValueError):
        fa.generate()


def test_gnl2026_extra_column(tmp_path):
    holdings = copy_sample(tmp_path, "holdings.xlsx")
    gnl2025 = copy_sample(tmp_path, "gnl_2025.xlsx")
    gnl2026 = copy_sample(tmp_path, "gnl_2026.xlsx")

    add_extra_column(gnl2026)

    fa = ScheduleFA("QCOM", 2025, "etrade")
    fa.set_data(
        owned=holdings,
        sold_within_reporting_year=gnl2025,
        sold_after_reporting_year=gnl2026,
    )

    with pytest.raises(ValueError):
        fa.generate()


def test_gnl2026_column_order(tmp_path):
    holdings = copy_sample(tmp_path, "holdings.xlsx")
    gnl2025 = copy_sample(tmp_path, "gnl_2025.xlsx")
    gnl2026 = copy_sample(tmp_path, "gnl_2026.xlsx")

    reorder_columns(
        gnl2026,
        "Date Sold",
        "Quantity",
    )

    fa = ScheduleFA("QCOM", 2025, "etrade")
    fa.set_data(
        owned=holdings,
        sold_within_reporting_year=gnl2025,
        sold_after_reporting_year=gnl2026,
    )

    with pytest.raises(ValueError):
        fa.generate()


# --------------------------------------------------------------------
# Corrupted workbooks
# --------------------------------------------------------------------


def test_corrupted_holdings(tmp_path):
    holdings = copy_sample(tmp_path, "holdings.xlsx")
    gnl2025 = copy_sample(tmp_path, "gnl_2025.xlsx")
    gnl2026 = copy_sample(tmp_path, "gnl_2026.xlsx")

    corrupt_file(holdings)

    fa = ScheduleFA("QCOM", 2025, "etrade")
    fa.set_data(
        owned=holdings,
        sold_within_reporting_year=gnl2025,
        sold_after_reporting_year=gnl2026,
    )

    with pytest.raises(Exception):
        fa.generate()


def test_corrupted_gnl2025(tmp_path):
    holdings = copy_sample(tmp_path, "holdings.xlsx")
    gnl2025 = copy_sample(tmp_path, "gnl_2025.xlsx")
    gnl2026 = copy_sample(tmp_path, "gnl_2026.xlsx")

    corrupt_file(gnl2025)

    fa = ScheduleFA("QCOM", 2025, "etrade")
    fa.set_data(
        owned=holdings,
        sold_within_reporting_year=gnl2025,
        sold_after_reporting_year=gnl2026,
    )

    with pytest.raises(Exception):
        fa.generate()


def test_corrupted_gnl2026(tmp_path):
    holdings = copy_sample(tmp_path, "holdings.xlsx")
    gnl2025 = copy_sample(tmp_path, "gnl_2025.xlsx")
    gnl2026 = copy_sample(tmp_path, "gnl_2026.xlsx")

    corrupt_file(gnl2026)

    fa = ScheduleFA("QCOM", 2025, "etrade")
    fa.set_data(
        owned=holdings,
        sold_within_reporting_year=gnl2025,
        sold_after_reporting_year=gnl2026,
    )

    with pytest.raises(Exception):
        fa.generate()


# --------------------------------------------------------------------
# Zero-byte workbooks
# --------------------------------------------------------------------


def test_zero_byte_holdings(tmp_path):
    holdings = copy_sample(tmp_path, "holdings.xlsx")
    gnl2025 = copy_sample(tmp_path, "gnl_2025.xlsx")
    gnl2026 = copy_sample(tmp_path, "gnl_2026.xlsx")

    truncate_file(holdings)

    fa = ScheduleFA("QCOM", 2025, "etrade")
    fa.set_data(
        owned=holdings,
        sold_within_reporting_year=gnl2025,
        sold_after_reporting_year=gnl2026,
    )

    with pytest.raises(Exception):
        fa.generate()
