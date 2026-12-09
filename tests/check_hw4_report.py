
"""Проверки финансового отчёта при ошибках API ЦБ."""

import logging
from pathlib import Path
from tempfile import TemporaryDirectory

import requests_mock

from prime.hw4_db import get_variant, get_postgres_revenue
from prime.hw4_cache import get_cached_rates
from prime.hw4_report import build_report, print_report


def check_report_error(
    first_day,
    last_day,
    currency,
    revenue_rows,
    status_code,
    expected_attempts,
):
    """Проверить сохранность отчёта при ошибке API."""

    print(f"\n=== REPORT CHECK: HTTP {status_code} ===")

    url = "https://www.cbr.ru/scripts/XML_daily.asp"
    failed_day = first_day.strftime("%d/%m/%Y")

    with TemporaryDirectory() as temp_dir:
        db_path = Path(temp_dir) / "test_cache.sqlite"

        with requests_mock.Mocker(real_http=True) as api:
            failed = api.get(
                f"{url}?date_req={failed_day}",
                status_code=status_code,
            )

            rate_rows = get_cached_rates(
                first_day,
                last_day,
                currency,
                db_path,
            )

            report = build_report(revenue_rows, rate_rows)

            print()
            print_report(report)
            print()

            print("Number of days:", len(report))
            print("Failed day requests:", failed.call_count)
            print("Total HTTP requests:", api.call_count)

            assert len(report) == 7
            assert failed.call_count == expected_attempts
            assert api.call_count == 6 + expected_attempts

            assert report[0]["day"] == first_day
            assert report[0]["rate"] is None
            assert report[0]["revenue_currency"] is None
            assert report[0]["error"] == f"HTTP {status_code}"

            assert sum(
                row["revenue_currency"] is None
                for row in report
            ) == 1

            assert [
                row["revenue_kopecks"] for row in report
            ] == [
                row["revenue_kopecks"] for row in revenue_rows
            ]

            print(f"REPORT CHECK {status_code} PASSED")


def main():
    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s %(levelname)s: %(message)s",
    )

    first_day, last_day, currency = get_variant(31)

    revenue_rows = get_postgres_revenue(
        first_day,
        last_day,
    )

    check_report_error(
        first_day,
        last_day,
        currency,
        revenue_rows,
        status_code=503,
        expected_attempts=3,
    )

    check_report_error(
        first_day,
        last_day,
        currency,
        revenue_rows,
        status_code=403,
        expected_attempts=1,
    )

    print("\nALL REPORT CHECKS PASSED")


if __name__ == "__main__":
    main()
