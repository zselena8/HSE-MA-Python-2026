"""Локальный кеш курсов Банка России для ДЗ-4."""

import sqlite3

from pathlib import Path
from datetime import date, timedelta
from decimal import Decimal

from prime.hw4_cbr import get_rate_safely


CACHE_PATH = Path("data/hw4_cache.sqlite")


def init_cache(db_path: Path = CACHE_PATH) -> None:
    """Создать локальную базу и таблицу курсов."""

    db_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    conn = sqlite3.connect(db_path)

    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS fx_rates (
                on_date TEXT NOT NULL,
                currency TEXT NOT NULL,
                cbr_date TEXT NOT NULL,
                rate TEXT NOT NULL,
                PRIMARY KEY (on_date, currency)
            )
        """)

        conn.commit()

    finally:
        conn.close()


def save_rate(
    result: dict,
    db_path: Path = CACHE_PATH,
) -> None:
    """Сохранить успешно полученный курс."""

    if result["rate"] is None or result["error"] is not None:
        return

    init_cache(db_path)

    conn = sqlite3.connect(db_path)

    try:
        conn.execute(
            """
            INSERT INTO fx_rates (
                on_date,
                currency,
                cbr_date,
                rate
            )
            VALUES (?, ?, ?, ?)

            ON CONFLICT (on_date, currency)
            DO UPDATE SET
                cbr_date = excluded.cbr_date,
                rate = excluded.rate
            """,
            (
                result["on_date"].isoformat(),
                result["currency"],
                result["cbr_date"].isoformat(),
                str(result["rate"]),
            ),
        )

        conn.commit()

    finally:
        conn.close()


def load_rate(
    day: date,
    currency: str,
    db_path: Path = CACHE_PATH,
) -> dict | None:
    """Получить сохранённый курс."""

    init_cache(db_path)

    conn = sqlite3.connect(db_path)

    try:
        row = conn.execute(
            """
            SELECT on_date, currency, cbr_date, rate
            FROM fx_rates
            WHERE on_date = ?
              AND currency = ?
            """,
            (day.isoformat(), currency),
        ).fetchone()

    finally:
        conn.close()

    if row is None:
        return None

    return {
        "on_date": date.fromisoformat(row[0]),
        "currency": row[1],
        "cbr_date": date.fromisoformat(row[2]),
        "rate": Decimal(row[3]),
        "error": None,
    }


def get_cached_rate(
    day: date,
    currency: str,
    db_path: Path = CACHE_PATH,
) -> dict:
    """Получить курс из кеша или запросить у ЦБ."""

    cached = load_rate(day, currency, db_path)

    if cached is not None:
        return cached

    result = get_rate_safely(day, currency)

    save_rate(result, db_path)

    return result


def get_cached_rates(
    first_day: date,
    last_day: date,
    currency: str,
    db_path: Path = CACHE_PATH,
) -> list[dict]:
    """Получить курсы за период."""

    results = []
    day = first_day

    while day <= last_day:

        result = get_cached_rate(
            day, currency, db_path
        )

        results.append(result)

        day += timedelta(days=1)

    return results


def refresh_rate(
    day: date,
    currency: str,
    db_path: Path = CACHE_PATH,
) -> dict:
    """Принудительно обновить курс за выбранную дату."""

    result = get_rate_safely(day, currency)

    save_rate(result, db_path)

    return result

