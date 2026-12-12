"""HTTP-клиент Monitora API: запросы, повторы, ошибки."""

from __future__ import annotations

import json
import os
import random
import time
import uuid
from typing import Any, Dict, Iterator, Mapping, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import __version__
from ._errors import MonitoraError

DEFAULT_BASE_URL = "https://app.monitora.ru/api/v1"
FINAL = ("done", "partial", "failed", "canceled")


def _clean(params: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    """Убрать пустые параметры и привести булевы к виду, который понимает API."""
    out: Dict[str, Any] = {}
    for key, value in (params or {}).items():
        if value is None:
            continue
        if isinstance(value, bool):
            value = "true" if value else "false"
        elif isinstance(value, (list, tuple)):
            value = ",".join(str(v) for v in value)
        out[key] = value
    return out


class Client:
    """Клиент Monitora API.

    >>> from monitora import Monitora
    >>> m = Monitora()  # ключ из MONITORA_API_KEY
    >>> m.locations.find("Казань")
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 60.0,
        max_retries: int = 3,
    ) -> None:
        key = api_key or os.environ.get("MONITORA_API_KEY") or os.environ.get("MONITORA_KEY")
        if not key:
            raise MonitoraError(
                0,
                "missing_key",
                "Нет ключа API. Передайте api_key или задайте MONITORA_API_KEY. "
                "Ключ выпускается в кабинете Monitora, раздел «AI-агенты и API».",
            )
        self._key = key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries

        from ._resources import Categories, Locations, Runs

        self.categories = Categories(self)
        self.locations = Locations(self)
        self.runs = Runs(self)

    # Аккаунт

    def me(self) -> Dict[str, Any]:
        """Тариф, остатки на сегодня и возможности ключа."""
        return self.request("GET", "/me")

    def usage(self, *, date_from: Optional[str] = None, date_to: Optional[str] = None) -> Dict[str, Any]:
        """Расход по дням. Даты — YYYY-MM-DD."""
        return self.request("GET", "/usage", params={"from": date_from, "to": date_to})

    # Транспорт

    def request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Mapping[str, Any]] = None,
        body: Optional[Mapping[str, Any]] = None,
        idempotent: bool = False,
        raw: bool = False,
    ) -> Any:
        url = self.base_url + path
        query = _clean(params)
        if query:
            url += "?" + urlencode(query)

        headers = {
            "Authorization": f"Bearer {self._key}",
            "Accept": "application/json",
            "User-Agent": f"monitora-python/{__version__}",
        }
        data = None
        if body is not None:
            data = json.dumps({k: v for k, v in body.items() if v is not None}).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if idempotent:
            # Один ключ на все попытки: повтор после обрыва не запустит второй сбор
            headers["Idempotency-Key"] = str(uuid.uuid4())

        attempt = 0
        while True:
            try:
                with urlopen(Request(url, data=data, method=method, headers=headers), timeout=self.timeout) as res:
                    content = res.read()
                    if raw:
                        return content
                    return json.loads(content) if content else None
            except HTTPError as e:
                retry_after = e.headers.get("Retry-After") if e.headers else None
                if e.code in (429, 503) and attempt < self.max_retries:
                    attempt += 1
                    time.sleep(self._delay(attempt, retry_after))
                    continue
                raise MonitoraError.from_response(e.code, e.read()) from None
            except URLError as e:
                if attempt < self.max_retries and (method == "GET" or idempotent):
                    attempt += 1
                    time.sleep(self._delay(attempt, None))
                    continue
                raise MonitoraError(0, "network_error", f"Нет связи с {self.base_url}: {e.reason}") from None

    @staticmethod
    def _delay(attempt: int, retry_after: Optional[str]) -> float:
        if retry_after and retry_after.isdigit():
            return float(retry_after)
        return min(30.0, 2 ** attempt) + random.random()

    def paginate(self, path: str, params: Optional[Mapping[str, Any]] = None) -> Iterator[Dict[str, Any]]:
        """Все элементы списка, страница за страницей."""
        query = dict(params or {})
        while True:
            page = self.request("GET", path, params=query)
            yield from page.get("data", [])
            cursor = page.get("nextCursor")
            if not cursor:
                return
            query["cursor"] = cursor
