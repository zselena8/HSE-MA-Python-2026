
"""Проверки кеширования курсов ЦБ для ДЗ-4."""

import logging
import sqlite3

from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

import requests_mock

from prime.hw4_cbr import URL
from prime.hw4_cache import get_cached_rates, init_cache
from prime.hw4_db import get_variant


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s: %(message)s",
)


def count_records(db_path: Path) -> int:
    """Посчитать количество записей в кеше."""

    init_cache(db_path)

    conn = sqlite3.connect(db_path)

    try:
        return conn.execute(
            "SELECT COUNT(*) FROM fx_rates"
        ).fetchone()[0]

    finally:
        conn.close()


def print_results(results: list[dict]) -> None:
    """Вывести результаты получения курсов."""

    for row in results:
        print(
            row["on_date"],
            row["cbr_date"],
            row["currency"],
            row["rate"],
            row["error"],
            sep=" | ",
        )

    print("Total days:", len(results))

    print(
        "Successful:",
        sum(row["rate"] is not None for row in results),
    )

    print(
        "Failed:",
        sum(row["rate"] is None for row in results),
    )



def check_503(
    first_day: date,
    last_day: date,
    currency: str,
    db_path: Path,
) -> list[dict]:
    """Проверить обработку ошибки 503."""

    print("\n=== CHECK 1: HTTP 503 ===")

    assert count_records(db_path) == 0

    failed_day = first_day

    failed_url = (
        f"{URL}?date_req="
        f"{failed_day.strftime('%d/%m/%Y')}"
    )

    with requests_mock.Mocker(real_http=True) as api:

        failed = api.get(
            failed_url,
            status_code=503,
        )

        results = get_cached_rates(
            first_day,
            last_day,
            currency,
            db_path,
        )

        print_results(results)

        print("HTTP requests:", api.call_count)
        print("Failed day requests:", failed.call_count)

        assert api.call_count == 9
        assert failed.call_count == 3

    count = count_records(db_path)

    print("Records in cache:", count)

    assert len(results) == 7
    assert count == 6

    assert sum(
        row["rate"] is None for row in results
    ) == 1

    assert results[0]["on_date"] == failed_day
    assert results[0]["rate"] is None
    assert results[0]["error"] == "HTTP 503"

    print("CHECK 1 PASSED")

    return results


def check_recovery(
    first_day: date,
    last_day: date,
    currency: str,
    db_path: Path,
) -> list[dict]:
    """Проверить дозагрузку отсутствующего курса."""

    print("\n=== CHECK 2: API RECOVERY ===")

    count_before = count_records(db_path)
    print("Records before:", count_before)

    assert count_before == 6

    with requests_mock.Mocker(real_http=True) as api:

        results = get_cached_rates(
            first_day,
            last_day,
            currency,
            db_path,
        )

        print_results(results)

        print("HTTP requests:", api.call_count)

        assert api.call_count == 1

        requested_date = api.request_history[0].qs["date_req"][0]

        print("Requested date:", requested_date)

        assert requested_date == first_day.strftime("%d/%m/%Y")

    count_after = count_records(db_path)

    print("Records after:", count_after)

    assert len(results) == 7
    assert count_after == 7

    assert all(
        row["rate"] is not None
        and row["error"] is None
        for row in results
    )

    print("CHECK 2 PASSED")

    return results


def check_repeat(
    first_day: date,
    last_day: date,
    currency: str,
    db_path: Path,
    previous_results: list[dict],
) -> None:
    """Проверить повторный запуск с заполненным кешем."""

    print("\n=== CHECK 3: REPEAT RUN ===")

    count_before = count_records(db_path)

    print("Records before:", count_before)

    assert count_before == 7

    with requests_mock.Mocker() as api:

        results = get_cached_rates(
            first_day,
            last_day,
            currency,
            db_path,
        )

        print_results(results)

        print("HTTP requests:", api.call_count)

        assert api.call_count == 0

    count_after = count_records(db_path)

    print("Records after:", count_after)
    print("Results unchanged:", results == previous_results)

    assert len(results) == 7
    assert count_after == count_before
    assert results == previous_results

    print("CHECK 3 PASSED")


def check_403(
    first_day: date,
    last_day: date,
    currency: str,
    db_path: Path,
) -> None:
    """Проверить обработку HTTP 403 без повторных попыток."""

    print("\n=== CHECK 4: HTTP 403 ===")

    failed_day = first_day

    url = "https://www.cbr.ru/scripts/XML_daily.asp"

    with requests_mock.Mocker(real_http=True) as api:

        failed = api.get(
            f"{url}?date_req={failed_day.strftime('%d/%m/%Y')}",
            status_code=403,
        )

        results = get_cached_rates(
            first_day,
            last_day,
            currency,
            db_path,
        )

        print_results(results)

        print("HTTP requests:", api.call_count)
        print("Failed day requests:", failed.call_count)

        assert api.call_count == 7
        assert failed.call_count == 1

    count = count_records(db_path)

    print("Records in cache:", count)

    assert len(results) == 7
    assert count == 6

    assert sum(
        row["rate"] is None for row in results
    ) == 1

    assert results[0]["on_date"] == failed_day
    assert results[0]["rate"] is None
    assert results[0]["error"] == "HTTP 403"

    assert all(
        row["rate"] is not None
        and row["error"] is None
        for row in results[1:]
    )

    print("CHECK 4 PASSED")



if __name__ == "__main__":

    first_day, last_day, currency = get_variant(31)

    with TemporaryDirectory() as temp_dir:

        db_path = Path(temp_dir) / "test_503.sqlite"

        check_503(
            first_day,
            last_day,
            currency,
            db_path,
        )

        previous_results = check_recovery(
            first_day,
            last_day,
            currency,
            db_path,
        )

        check_repeat(
            first_day,
            last_day,
            currency,
            db_path,
            previous_results,
        )

        db_path_403 = Path(temp_dir) / "test_403.sqlite"

        check_403(
            first_day,
            last_day,
            currency,
            db_path_403,
        )
