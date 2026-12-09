"""Расчёт ежедневной выручки для ДЗ-4."""

from datetime import date, datetime, timedelta, timezone

from prime.config import get_engine, get_clickhouse_client


POSTGRES_SQL = """
SELECT
    CAST(paid_at AT TIME ZONE 'UTC' AS date) AS day,
    COUNT(*) AS attempts,
    COUNT(*) FILTER (
        WHERE status = 'success'
    ) AS successful,
    COALESCE(
        SUM(amount) FILTER (WHERE status = 'success'),
        0
    ) * 100 AS revenue_kopecks
FROM prime.payments
WHERE paid_at >= :start
  AND paid_at < :end
GROUP BY 1
ORDER BY 1
"""


CLICKHOUSE_SQL = """
SELECT
    toDate(paid_at, 'UTC') AS day,
    count() AS attempts,
    countIf(status = 'success') AS successful,
    sumIf(amount, status = 'success') * 100 AS revenue_kopecks
FROM prime.payments
WHERE paid_at >= {start:DateTime('UTC')}
  AND paid_at < {end:DateTime('UTC')}
GROUP BY day
ORDER BY day
"""


def get_variant(variant: int):
    """Определить даты отчётной недели и валюту."""

    if variant < 1:
        raise ValueError(
            "Номер варианта должен быть положительным"
        )

    first_day = date(2025, 4, 7) + timedelta(days=variant - 1)
    last_day = first_day + timedelta(days=6)

    currencies = ["USD", "CNY", "JPY"]
    currency = currencies[(variant - 1) % 3]

    return first_day, last_day, currency


def get_postgres_revenue(first_day: date, last_day: date):
    """Получить ежедневную выручку из PostgreSQL."""

    from sqlalchemy import text

    start = datetime.combine(
        first_day,
        datetime.min.time(),
        tzinfo=timezone.utc,
    )

    end = datetime.combine(
        last_day + timedelta(days=1),
        datetime.min.time(),
        tzinfo=timezone.utc,
    )

    engine = get_engine()

    try:
        with engine.connect() as conn:
            rows = conn.execute(
                text(POSTGRES_SQL),
                {"start": start, "end": end},
            ).mappings().all()
    finally:
        engine.dispose()

    by_day = {row["day"]: row for row in rows}

    result = []
    day = first_day

    while day <= last_day:
        row = by_day.get(day)

        result.append({
            "day": day,
            "attempts": int(row["attempts"]) if row else 0,
            "successful": int(row["successful"]) if row else 0,
            "revenue_kopecks": int(row["revenue_kopecks"]) if row else 0,
        })

        day += timedelta(days=1)

    return result


def get_clickhouse_revenue(first_day: date, last_day: date):
    """Получить ежедневную выручку из ClickHouse."""

    start = datetime.combine(
        first_day,
        datetime.min.time(),
        tzinfo=timezone.utc,
    )

    end = datetime.combine(
        last_day + timedelta(days=1),
        datetime.min.time(),
        tzinfo=timezone.utc,
    )

    client = get_clickhouse_client()

    try:
        rows = client.query(
            CLICKHOUSE_SQL,
            parameters={"start": start, "end": end},
        ).result_rows
    finally:
        client.close()

    by_day = {row[0]: row for row in rows}

    result = []
    day = first_day

    while day <= last_day:
        row = by_day.get(day)

        result.append({
            "day": day,
            "attempts": int(row[1]) if row else 0,
            "successful": int(row[2]) if row else 0,
            "revenue_kopecks": int(row[3]) if row else 0,
        })

        day += timedelta(days=1)

    return result


def compare_revenue(postgres_rows, clickhouse_rows):
    """Сверить ежедневные показатели двух баз."""

    postgres_by_day = {
        row["day"]: row for row in postgres_rows
    }

    clickhouse_by_day = {
        row["day"]: row for row in clickhouse_rows
    }

    days = sorted(
        set(postgres_by_day) | set(clickhouse_by_day)
    )

    metrics = [
        "attempts",
        "successful",
        "revenue_kopecks",
    ]

    for day in days:
        if day not in postgres_by_day:
            raise ValueError(
                f"{day}: дата отсутствует в PostgreSQL"
            )

        if day not in clickhouse_by_day:
            raise ValueError(
                f"{day}: дата отсутствует в ClickHouse"
            )

        for metric in metrics:
            pg_value = postgres_by_day[day][metric]
            ch_value = clickhouse_by_day[day][metric]

            if pg_value != ch_value:
                raise ValueError(
                    f"{day}: расхождение по {metric}. "
                    f"PostgreSQL={pg_value}, "
                    f"ClickHouse={ch_value}"
                )

    return True