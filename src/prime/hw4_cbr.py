
"""Получение официальных курсов валют Банка России."""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import xml.etree.ElementTree as ET
import time
import logging

import requests




URL = "https://www.cbr.ru/scripts/XML_daily.asp"
TIMEOUT = (3, 10)
ATTEMPTS = 3

RETRY_STATUSES = {429} | set(range(500, 600))

log = logging.getLogger(__name__)




def get(url: str, params: dict) -> bytes:
    """Скачать ответ сервера с повторными попытками."""

    requested_date = params.get("date_req")

    for attempt in range(1, ATTEMPTS + 1):

        try:
            response = requests.get(
                url,
                params=params,
                timeout=TIMEOUT,
            )

        except (requests.ConnectionError, requests.Timeout) as error:

            if attempt == ATTEMPTS:
                log.error(
                    "Дата %s: попытка %d, ошибка %s",
                    requested_date,
                    attempt,
                    type(error).__name__,
                )
                raise

            wait = 2 ** (attempt - 1)

            log.warning(
                "Дата %s: попытка %d, ошибка %s, ждём %d с",
                requested_date,
                attempt,
                type(error).__name__,
                wait,
            )

        else:

            if (
                response.status_code not in RETRY_STATUSES
                or attempt == ATTEMPTS
            ):

                if response.status_code >= 400:
                    log.error(
                        "Дата %s: попытка %d, HTTP %d",
                        requested_date,
                        attempt,
                        response.status_code,
                    )

                response.raise_for_status()

                return response.content

            retry_after = response.headers.get(
                "Retry-After", ""
            )

            wait = (
                int(retry_after)
                if retry_after.isdigit()
                else 2 ** (attempt - 1)
            )

            log.warning(
                "Дата %s: попытка %d, HTTP %d, ждём %d с",
                requested_date,
                attempt,
                response.status_code,
                wait,
            )

        time.sleep(wait)


def parse_rate(content: bytes, day: date, currency: str):
    """Извлечь курс нужной валюты из XML."""

    root = ET.fromstring(content)

    cbr_date = datetime.strptime(
        root.get("Date"), "%d.%m.%Y"
    ).date()

    for valute in root.iter("Valute"):
        if valute.findtext("CharCode") == currency:

            unit_rate = valute.findtext("VunitRate")

            if unit_rate:
                rate = Decimal(
                    unit_rate.replace(",", ".")
                )
            else:
                value = Decimal(
                    valute.findtext("Value").replace(",", ".")
                )
                nominal = Decimal(
                    valute.findtext("Nominal")
                )

                if not nominal.is_finite() or nominal <= 0:
                    raise ValueError("Некорректный номинал валюты")

                rate = value / nominal

            if not rate.is_finite() or rate <= 0:
                raise ValueError("Некорректный курс валюты")

            return {
                "on_date": day,
                "cbr_date": cbr_date,
                "currency": currency,
                "rate": rate,
            }

    raise ValueError(
        f"Валюта {currency} не найдена за {day}"
    )


def get_rate(day: date, currency: str):
    """Получить курс валюты на запрошенную дату."""

    content = get(
        URL,
        {"date_req": day.strftime("%d/%m/%Y")},
    )

    return parse_rate(content, day, currency)



def get_rate_safely(day: date, currency: str):
    """Получить курс, не прерывая формирование отчёта."""

    try:
        result = get_rate(day, currency)
        result["error"] = None
        return result

    except requests.HTTPError as error:
        reason = f"HTTP {error.response.status_code}"

    except requests.RequestException as error:
        reason = type(error).__name__

    except (
        ET.ParseError,
        ValueError,
        InvalidOperation,
        TypeError,
        AttributeError,
    ) as error:
        reason = f"Некорректный XML или курс: {error}"

    log.error(
        "Дата %s, валюта %s: курс не получен. %s",
        day,
        currency,
        reason,
    )

    return {
        "on_date": day,
        "cbr_date": None,
        "currency": currency,
        "rate": None,
        "error": reason,
    }
