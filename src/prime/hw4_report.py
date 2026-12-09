
"""Формирование недельного отчёта по выручке."""

from decimal import Decimal, ROUND_HALF_UP
import pandas as pd

from prime.hw4_db import get_variant, get_postgres_revenue
from prime.hw4_cache import get_cached_rates


def build_report(
    revenue_rows: list[dict],
    rate_rows: list[dict],
) -> list[dict]:
    """Объединить выручку и курсы валют по датам."""

    rates_by_day = {
        row["on_date"]: row
        for row in rate_rows
    }

    report = []

    for row in revenue_rows:

        day = row["day"]
        rate_info = rates_by_day[day]

        revenue_rub = (
            Decimal(row["revenue_kopecks"]) / Decimal("100")
        )

        rate = rate_info["rate"]

        revenue_currency = None

        if rate is not None:
            revenue_currency = (
                revenue_rub / rate
            ).quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP,
            )

        report.append({
            "day": day,
            "attempts": row["attempts"],
            "successful": row["successful"],
            "revenue_kopecks": row["revenue_kopecks"],
            "revenue_rub": revenue_rub,
            "currency": rate_info["currency"],
            "cbr_date": rate_info["cbr_date"],
            "rate": rate,
            "revenue_currency": revenue_currency,
            "error": rate_info["error"],
        })

    return report



def print_report(report: list[dict]) -> None:
    """Вывести недельный отчёт в виде таблицы."""

    df = pd.DataFrame(report)

    columns = [
        "day",
        "attempts",
        "successful",
        "revenue_kopecks",
        "revenue_rub",
        "currency",
        "cbr_date",
        "rate",
        "revenue_currency",
        "error",
    ]

    df = df[columns]

    
    df = df.fillna("")

    df = df.rename(columns={
        "day": "Date",
        "attempts": "Attempts",
        "successful": "Success",
        "revenue_kopecks": "Kopecks",
        "revenue_rub": "RUB",
        "currency": "CCY",
        "cbr_date": "CBR date",
        "rate": "Rate",
        "revenue_currency": "FX revenue",
        "error": "Error",
    })

    print(df.to_string(index=False))
