"""Проверка обновления исправленного курса ЦБ."""

import sqlite3
import xml.etree.ElementTree as ET

from pathlib import Path
from tempfile import TemporaryDirectory
from decimal import Decimal

import requests
import requests_mock

from prime.hw4_db import (
    get_variant,
    get_postgres_revenue,
)

from prime.hw4_cbr import URL

from prime.hw4_cache import (
    get_cached_rates,
    refresh_rate,
    load_rate,
)

from prime.hw4_report import (
    build_report,
    print_report,
)


def count_records(db_path):
    """Посчитать записи в кеше."""

    conn = sqlite3.connect(db_path)

    try:
        return conn.execute(
            "SELECT COUNT(*) FROM fx_rates"
        ).fetchone()[0]

    finally:
        conn.close()


def count_day_records(db_path, day, currency):
    """Посчитать записи для выбранной даты и валюты."""

    conn = sqlite3.connect(db_path)

    try:
        return conn.execute(
            """
            SELECT COUNT(*)
            FROM fx_rates
            WHERE on_date = ?
              AND currency = ?
            """,
            (day.isoformat(), currency),
        ).fetchone()[0]

    finally:
        conn.close()


def main():

    first_day, last_day, currency = get_variant(31)

    revenue_rows = get_postgres_revenue(
        first_day,
        last_day,
    )

    with TemporaryDirectory() as temp_dir:

        db_path = Path(temp_dir) / "refresh.sqlite"

        rates_before = get_cached_rates(
            first_day,
            last_day,
            currency,
            db_path,
        )

        report_before = build_report(
            revenue_rows,
            rates_before,
        )

        old_rate = rates_before[0]["rate"]

        assert old_rate is not None

        new_rate = old_rate + Decimal("1")

        count_before = count_records(db_path)

        assert count_before == 7

        print("=== BEFORE REFRESH ===")
        print_report(report_before)

        response = requests.get(
            URL,
            params={
                "date_req": first_day.strftime("%d/%m/%Y")
            },
            timeout=(3, 10),
        )

        response.raise_for_status()

        root = ET.fromstring(response.content)

        for valute in root.iter("Valute"):

            if valute.findtext("CharCode") == currency:

                nominal = Decimal(
                    valute.findtext("Nominal")
                )

                valute.find("Value").text = str(
                    new_rate * nominal
                ).replace(".", ",")

                unit = valute.find("VunitRate")

                if unit is None:
                    unit = ET.SubElement(
                        valute,
                        "VunitRate",
                    )

                unit.text = str(
                    new_rate
                ).replace(".", ",")

                break

        corrected_xml = ET.tostring(
            root,
            encoding="utf-8",
            xml_declaration=True,
        )

        with requests_mock.Mocker() as api:

            api.get(
                URL,
                content=corrected_xml,
            )

            updated = refresh_rate(
                first_day,
                currency,
                db_path,
            )

            rates_after = get_cached_rates(
                first_day,
                last_day,
                currency,
                db_path,
            )

            http_requests = api.call_count

        report_after = build_report(
            revenue_rows,
            rates_after,
        )

        count_after = count_records(db_path)

        day_records = count_day_records(
            db_path,
            first_day,
            currency,
        )

        print("\n=== AFTER REFRESH ===")
        print_report(report_after)

        print("\nOld rate:", old_rate)
        print("New rate:", updated["rate"])

        print(
            "FX revenue before:",
            report_before[0]["revenue_currency"],
        )

        print(
            "FX revenue after:",
            report_after[0]["revenue_currency"],
        )

        print("Records before:", count_before)
        print("Records after:", count_after)
        print("Records for refreshed day:", day_records)
        print("HTTP requests:", http_requests)

        assert updated["rate"] == new_rate

        assert load_rate(
            first_day,
            currency,
            db_path,
        )["rate"] == new_rate

        assert count_before == count_after == 7
        assert day_records == 1
        assert http_requests == 1

        assert (
            report_before[0]["revenue_currency"]
            != report_after[0]["revenue_currency"]
        )

        assert report_before[1:] == report_after[1:]

        for before, after in zip(
            report_before,
            report_after,
        ):

            for metric in [
                "attempts",
                "successful",
                "revenue_kopecks",
                "revenue_rub",
            ]:

                assert before[metric] == after[metric]

        print("RUB revenue unchanged: True")
        print("Other days unchanged: True")
        print("REFRESH CHECK PASSED")


if __name__ == "__main__":
    main()