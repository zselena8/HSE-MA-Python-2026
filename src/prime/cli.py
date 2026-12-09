"""Интерфейс командной строки проекта ПРАЙМ."""

import argparse
import logging
import subprocess
import sys

from datetime import timedelta

from prime.hw4_db import (
    get_variant,
    get_postgres_revenue,
    get_clickhouse_revenue,
    compare_revenue,
)


def run_hw4_report(variant):
    """Сформировать недельный финансовый отчёт."""

    from prime.hw4_cache import get_cached_rates
    from prime.hw4_report import build_report, print_report

    first_day, last_day, currency = get_variant(variant)

    revenue_rows = get_postgres_revenue(
        first_day,
        last_day,
    )

    rate_rows = get_cached_rates(
        first_day,
        last_day,
        currency,
    )

    report = build_report(revenue_rows, rate_rows)

    print(f"Variant: {variant}")
    print(f"Period: {first_day} - {last_day}")
    print(f"Currency: {currency}")
    print()

    print_report(report)

    print()
    print("Number of days:", len(report))


def run_hw4_benchmark(variant, repeats, days=7):
    """Сравнить данные и производительность двух баз."""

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

    print(f"Variant: {variant}")
    print(f"Period: {first_day} - {last_day}")

    print("\n=== DATA COMPARISON ===")

    postgres_rows = get_postgres_revenue(
        first_day,
        last_day,
    )

    clickhouse_rows = get_clickhouse_revenue(
        first_day,
        last_day,
    )

    compare_revenue(postgres_rows, clickhouse_rows)

    print("PostgreSQL days:", len(postgres_rows))
    print("ClickHouse days:", len(clickhouse_rows))
    print("All metrics match")
    print("COMPARISON PASSED")

    for source in ["postgres", "clickhouse"]:

        print(
            f"\n=== BENCHMARK: {source.upper()} ===",
            flush=True,
        )

        subprocess.run(
            [
                sys.executable,
                "-m",
                "prime.hw4_benchmark",
                "--source",
                source,
                "--variant",
                str(variant),
                "--repeats",
                str(repeats),
                "--days",
                str(days),
            ],
            check=True,
        )

    print("\nBENCHMARK COMPLETED")


def main():
    """Обработать команду пользователя."""

    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s %(levelname)s: %(message)s",
    )

    parser = argparse.ArgumentParser(
        description="Система мониторинга ПРАЙМ"
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
    )

    report_parser = subparsers.add_parser(
        "hw4-report",
        help="Недельный отчёт по выручке и курсам ЦБ",
    )

    report_parser.add_argument(
        "--variant",
        type=int,
        required=True,
        help="Номер варианта",
    )

    benchmark_parser = subparsers.add_parser(
        "hw4-benchmark",
        help="Сравнение PostgreSQL и ClickHouse",
    )

    benchmark_parser.add_argument(
        "--variant",
        type=int,
        required=True,
        help="Номер варианта",
    )

    benchmark_parser.add_argument(
        "--repeats",
        type=int,
        default=3,
        help="Количество измерений",
    )

    benchmark_parser.add_argument(
        "--days",
        type=int,
        default=7,
        help="Продолжительность периода",
    )

    args = parser.parse_args()

    try:
        if args.command == "hw4-report":
            run_hw4_report(args.variant)

        elif args.command == "hw4-benchmark":
            run_hw4_benchmark(
                args.variant,
                args.repeats,
                args.days,
            )

    except ValueError as exc:
        logging.error("%s", exc)
        raise SystemExit(1)

    except Exception as exc:
        logging.error(
            "Команда %s прервана: %s",
            args.command,
            type(exc).__name__,
        )
        raise SystemExit(1)


if __name__ == "__main__":
    main()