from pathlib import Path

from itr_schedule_fa import ScheduleFA


def test_constructor():
    fa = ScheduleFA(
        ticker="QCOM",
        year=2025,
        broker="etrade",
    )

    assert fa.ticker == "QCOM"
    assert fa.year == 2025
    assert fa.broker == "etrade"


def test_generate_schedule_fa():

    root = Path(__file__).parent / "data"

    fa = ScheduleFA(
        ticker="QCOM",
        broker="etrade",
        year=2025,
    )

    fa.set_data(
        owned=root / "holdings.xlsx",
        sold_within_reporting_year=root / "gnl_2025.xlsx",
        sold_after_reporting_year=root / "gnl_2026.xlsx",
    )

    result = fa.generate()
    print(result)
    result.to_csv(root / "output_schedule_fa.csv", index=False)
    # expected = pd.read_csv(root / "expected_schedule_fa.csv")

    # pd.testing.assert_frame_equal(
    #     result.reset_index(drop=True),
    #     expected.reset_index(drop=True),
    # )


def test_generate_schedule_fa_gnl_missing_1():

    root = Path(__file__).parent / "data"

    fa = ScheduleFA(
        ticker="QCOM",
        broker="etrade",
        year=2025,
    )

    fa.set_data(
        owned=root / "holdings.xlsx",
        sold_after_reporting_year=root / "gnl_2026.xlsx",
    )

    result = fa.generate()
    print(result)
    result.to_csv(root / "output_schedule_fa.csv", index=False)


def test_generate_schedule_fa_gnl_missing_2():

    root = Path(__file__).parent / "data"

    fa = ScheduleFA(
        ticker="QCOM",
        broker="etrade",
        year=2025,
    )

    fa.set_data(
        owned=root / "holdings.xlsx",
        sold_within_reporting_year=root / "gnl_2025.xlsx",
        sold_after_reporting_year=root / "gnl_2026.xlsx",
    )

    result = fa.generate()
    print(result)
    result.to_csv(root / "output_schedule_fa.csv", index=False)


def test_generate_schedule_fa_gnl_missing_3():

    root = Path(__file__).parent / "data"

    fa = ScheduleFA(
        ticker="QCOM",
        broker="etrade",
        year=2025,
    )

    fa.set_data(owned=root / "holdings.xlsx")

    result = fa.generate()
    print(result)
    result.to_csv(root / "output_schedule_fa.csv", index=False)
