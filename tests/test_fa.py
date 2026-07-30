from pathlib import Path

from itr_schedule_fa import ScheduleFA

ROOT = Path(__file__).parent / "data"


def _create_fa():
    return ScheduleFA(
        ticker="QCOM",
        broker="etrade",
        year=2025,
    )


def test_constructor():
    fa = _create_fa()

    assert fa.ticker == "QCOM"
    assert fa.year == 2025
    assert fa.broker == "etrade"


def test_generate_schedule_fa():

    fa = _create_fa()

    fa.set_data(
        owned=ROOT / "holdings.xlsx",
        sold_within_reporting_year=ROOT / "gnl_2025.xlsx",
        sold_after_reporting_year=ROOT / "gnl_2026.xlsx",
    )

    fa.generate()

    result = fa.schedule_fa()
    print(result)
    result.to_csv(ROOT / "output_schedule_fa.csv", index=False)


def test_generate_schedule_fa_gnl_missing_1():

    fa = _create_fa()

    fa.set_data(
        owned=ROOT / "holdings.xlsx",
        sold_after_reporting_year=ROOT / "gnl_2026.xlsx",
    )

    fa.generate()

    result = fa.schedule_fa()
    print(result)
    result.to_csv(ROOT / "output_schedule_fa_missing1.csv", index=False)


def test_generate_schedule_fa_gnl_missing_2():

    fa = _create_fa()

    fa.set_data(
        owned=ROOT / "holdings.xlsx",
        sold_within_reporting_year=ROOT / "gnl_2025.xlsx",
    )

    fa.generate()

    result = fa.schedule_fa()
    print(result)
    result.to_csv(ROOT / "output_schedule_fa_missing2.csv", index=False)


def test_generate_schedule_fa_gnl_missing_3():

    fa = _create_fa()

    fa.set_data(
        owned=ROOT / "holdings.xlsx",
    )

    fa.generate()

    result = fa.schedule_fa()
    print(result)
    result.to_csv(ROOT / "output_schedule_fa_missing3.csv", index=False)


def test_gains_table():

    fa = _create_fa()

    fa.set_data(
        owned=ROOT / "holdings.xlsx",
        sold_within_reporting_year=ROOT / "gnl_2025.xlsx",
        sold_after_reporting_year=ROOT / "gnl_2026.xlsx",
    )

    fa.generate()

    result = fa.gains_table()
    print(result)
    result.to_csv(ROOT / "output_gains_table.csv")


def test_dividend_table():

    fa = _create_fa()

    fa.set_data(
        owned=ROOT / "holdings.xlsx",
        sold_within_reporting_year=ROOT / "gnl_2025.xlsx",
        sold_after_reporting_year=ROOT / "gnl_2026.xlsx",
    )

    fa.generate()

    result = fa.dividend_table()
    print(result)
    result.to_csv(ROOT / "output_dividend_table.csv")
