"""Сравнение производительности PostgreSQL и ClickHouse."""

import argparse
import logging
import sys

from datetime import datetime, timedelta, timezone
from statistics import median
from time import perf_counter

from prime.config import get_engine, get_clickhouse_client
from prime.hw4_db import (
    get_variant,
    POSTGRES_SQL,
    CLICKHOUSE_SQL,
)


def peak_mib() -> float:
    """Пиковая память процесса Python, МиБ."""

    if sys.platform == "win32":
        import psutil

        return psutil.Process().memory_info().peak_wset / 2**20

    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

    return peak / (
        2**20 if sys.platform == "darwin" else 2**10
    )


def measure_query(query, repeats):
    """Прогрев и измерение времени запросов."""

    query()

    times = []

    for _ in range(repeats):
        started = perf_counter()

        rows = query()

        elapsed = (perf_counter() - started) * 1000

        times.append(elapsed)

    return times, rows


def benchmark_postgres(start, end, repeats):
    """Измерить производительность PostgreSQL."""

    from sqlalchemy import text

    engine = get_engine()

    sql = text(POSTGRES_SQL)
    parameters = {"start": start, "end": end}

    try:
        with engine.connect() as conn:

            def query():
                return conn.execute(
                    sql,
                    parameters,
                ).mappings().all()

            return measure_query(query, repeats)

    finally:
        engine.dispose()


def benchmark_clickhouse(start, end, repeats):
    """Измерить производительность ClickHouse."""

    client = get_clickhouse_client()

    parameters = {
        "start": start,
        "end": end,
    }

    try:

        def query():
            return client.query(
                CLICKHOUSE_SQL,
                parameters=parameters,
            ).result_rows

        return measure_query(query, repeats)

    finally:
        client.close()


def run_benchmark(source, variant, repeats=3, days=7):
    """Запустить измерение для выбранной базы."""

    if repeats < 3:
        raise ValueError(
            "Необходимо минимум три повтора"
        )

    if days < 1:
        raise ValueError(
            "Количество дней должно быть положительным"
        )

    first_day, _, _ = get_variant(variant)
    last_day = first_day + timedelta(days=days - 1)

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

    if source == "postgres":
        times, rows = benchmark_postgres(
            start, end, repeats
        )

    elif source == "clickhouse":
        times, rows = benchmark_clickhouse(
            start, end, repeats
        )

    else:
        raise ValueError("Неизвестный источник данных")

    memory = peak_mib()

    print("Source:", source)
    print("Variant:", variant)
    print("Period:", first_day, "-", last_day)
    print("Period length:", days)
    print("Warm-up queries: 1")
    print("Number of repeats:", repeats)
    print("Number of rows:", len(rows))

    for number, elapsed in enumerate(times, start=1):
        print(f"Run {number}: {elapsed:.2f} ms")

    print(f"Median: {median(times):.2f} ms")
    print(f"Min: {min(times):.2f} ms")
    print(f"Max: {max(times):.2f} ms")
    print(f"Range: {max(times) - min(times):.2f} ms")
    print(f"Peak memory: {memory:.2f} MiB")


def main():
    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s %(levelname)s: %(message)s",
    )

    parser = argparse.ArgumentParser(
        description="Сравнение производительности баз"
    )

    parser.add_argument(
        "--source",
        choices=["postgres", "clickhouse"],
        required=True,
    )

    parser.add_argument(
        "--variant",
        type=int,
        required=True,
    )

    parser.add_argument(
        "--repeats",
        type=int,
        default=3,
    )

    parser.add_argument(
        "--days",
        type=int,
        default=7,
    )

    args = parser.parse_args()

    try:
        run_benchmark(
            args.source,
            args.variant,
            args.repeats,
            args.days,
        )

    except Exception as exc:
        logging.error(
            "Ошибка измерения %s: %s",
            args.source,
            type(exc).__name__,
        )
        raise SystemExit(1)


if __name__ == "__main__":
    main()