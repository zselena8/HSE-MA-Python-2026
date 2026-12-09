"""Подключение к учебным базам ПРАЙМ."""

import os

from dotenv import find_dotenv, load_dotenv


def get_engine():
    """Подключение к PostgreSQL."""

    from sqlalchemy import create_engine

    load_dotenv(find_dotenv(usecwd=True))

    dsn = os.environ.get("PRIME_DSN")

    if not dsn:
        raise RuntimeError(
            "Не найдена переменная PRIME_DSN"
        )

    return create_engine(dsn)


def get_clickhouse_client():
    """Подключение к ClickHouse."""

    import clickhouse_connect
    import requests

    load_dotenv(find_dotenv(usecwd=True))

    required = [
        "CH_HOST",
        "CH_PORT",
        "CH_USER",
        "CH_PASSWORD",
        "CH_DATABASE",
    ]

    for name in required:
        if not os.environ.get(name):
            raise RuntimeError(
                f"Не найдена переменная {name} в .env"
            )

    return clickhouse_connect.get_client(
        host=os.environ["CH_HOST"],
        port=int(os.environ["CH_PORT"]),
        username=os.environ["CH_USER"],
        password=os.environ["CH_PASSWORD"],
        database=os.environ["CH_DATABASE"],
        secure=True,
        verify=True,
        ca_cert=requests.certs.where(),
    )