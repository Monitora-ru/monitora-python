"""Разделы API: справочники и сборы."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any, Dict, Iterator, List, Optional
from urllib.parse import quote

from ._client import FINAL
from ._errors import MonitoraError

if TYPE_CHECKING:
    from ._client import Client


class Categories:
    def __init__(self, client: "Client") -> None:
        self._c = client

    def find(self, q: Optional[str] = None, *, parent: Optional[str] = None) -> List[Dict[str, Any]]:
        """Категории по части названия («телефоны») или разделы уровня ``parent``."""
        return self._c.request("GET", "/categories", params={"q": q, "parent": parent})["data"]

    def filters(self, slug: str) -> Dict[str, Any]:
        """Фильтры раздела с допустимыми значениями — для поля ``filters`` сбора."""
        return self._c.request("GET", f"/categories/{quote(slug, safe='')}/filters")


class Locations:
    def __init__(self, client: "Client") -> None:
        self._c = client

    def find(self, q: str, *, parent: Optional[int] = None) -> List[Dict[str, Any]]:
        """Город или регион по началу названия."""
        return self._c.request("GET", "/locations", params={"q": q, "parent": parent})["data"]

    def get(self, location_id: int) -> Dict[str, Any]:
        """Город с метро и районами."""
        return self._c.request("GET", f"/locations/{int(location_id)}")


class Runs:
    """Сборы: запуск, ожидание, результаты, слежение и выгрузка."""

    def __init__(self, client: "Client") -> None:
        self._c = client

    def list(
        self,
        *,
        status: Optional[str] = None,
        source: Optional[str] = None,
        created_from: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> Iterator[Dict[str, Any]]:
        """Все сборы пространства, свежие сверху. Страницы листаются сами."""
        return self._c.paginate(
            "/runs", {"status": status, "source": source, "createdFrom": created_from, "limit": limit}
        )

    def create(self, **request: Any) -> Dict[str, Any]:
        """Запустить сбор. Поля — как в ``POST /runs``: query, category, locations,
        url, kind, listings, details, sort, localFirst, filters, metro, districts,
        reviewPages, startAt, watch…

        >>> run = m.runs.create(query="iPhone 16 128", locations=[650400], listings=200)
        """
        return self._c.request("POST", "/runs", body=request, idempotent=True)

    def estimate(self, **request: Any) -> Dict[str, Any]:
        """Сколько спишет сбор и хватит ли лимита — ничего не запуская."""
        return self._c.request("POST", "/runs/estimate", body=request)

    def get(self, run_id: int) -> Dict[str, Any]:
        return self._c.request("GET", f"/runs/{int(run_id)}")

    def wait(self, run_id: int, *, poll: float = 15.0, timeout: float = 3600.0) -> Dict[str, Any]:
        """Дождаться конца сбора и вернуть его. ``failed`` и ``canceled`` — исключение."""
        deadline = time.monotonic() + timeout
        while True:
            run = self.get(run_id)
            if run["status"] in ("done", "partial"):
                return run
            if run["status"] in FINAL:
                raise MonitoraError(0, f"run_{run['status']}", run.get("note") or f"Сбор {run_id}: {run['status']}")
            if time.monotonic() > deadline:
                raise MonitoraError(0, "timeout", f"Сбор {run_id} не закончился за {int(timeout)} с")
            time.sleep(max(poll, 5.0))

    def cancel(self, run_id: int) -> Dict[str, Any]:
        return self._c.request("POST", f"/runs/{int(run_id)}/cancel")

    def delete(self, run_id: int) -> Dict[str, Any]:
        return self._c.request("DELETE", f"/runs/{int(run_id)}")

    def repeat(self, run_id: int, *, details: Optional[bool] = None) -> Dict[str, Any]:
        """Новый срез той же серии — чтобы было с чем сравнить."""
        return self._c.request("POST", f"/runs/{int(run_id)}/repeat", body={"details": details}, idempotent=True)

    def watch(
        self,
        run_id: int,
        *,
        on: bool = True,
        kind: Optional[str] = None,
        every_hours: Optional[int] = None,
        at: Optional[str] = None,
        weekdays: Optional[List[int]] = None,
        days: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Слежение: ``kind`` — hours (с ``every_hours``), daily (с ``at``) или weekly
        (с ``weekdays``, 0 — понедельник). ``on=False`` выключает."""
        body = {"on": on, "kind": kind, "everyHours": every_hours, "at": at, "weekdays": weekdays, "days": days}
        return self._c.request("POST", f"/runs/{int(run_id)}/watch", body=body)

    def listings(
        self,
        run_id: int,
        *,
        filter: Optional[str] = None,
        sort: Optional[str] = None,
        q: Optional[str] = None,
        price_min: Optional[int] = None,
        price_max: Optional[int] = None,
        fields: Optional[List[str]] = None,
        limit: Optional[int] = None,
    ) -> Iterator[Dict[str, Any]]:
        """Объявления сбора. ``filter``: cheap, expensive, fresh, demand, cut, raise,
        up, down, gone, promoted, shops, private, chances."""
        return self._c.paginate(
            f"/runs/{int(run_id)}/listings",
            {"filter": filter, "sort": sort, "q": q, "priceMin": price_min, "priceMax": price_max,
             "fields": fields, "limit": limit},
        )

    def listing(self, run_id: int, item_id: int) -> Dict[str, Any]:
        """Одно объявление с историей цены и места по срезам."""
        return self._c.request("GET", f"/runs/{int(run_id)}/listings/{int(item_id)}")

    def reviews(self, run_id: int, **params: Any) -> Iterator[Dict[str, Any]]:
        """Отзывы о магазине (сбор с ``kind="shop"`` и ``reviewPages``). Параметры:
        score, negative, answered, withText, withPhotos, q, item, from, to, sort."""
        return self._c.paginate(f"/runs/{int(run_id)}/reviews", params)

    def analytics(self, run_id: int, section: str = "summary") -> Dict[str, Any]:
        """Посчитанная аналитика: summary, prices, sellers, demand, promotion, cities,
        opportunities, reviews, changes."""
        return self._c.request("GET", f"/runs/{int(run_id)}/analytics/{quote(section, safe='')}")

    def export(self, run_id: int, format: str = "xlsx") -> bytes:
        """Весь сбор файлом: xlsx, csv или json."""
        return self._c.request("GET", f"/runs/{int(run_id)}/export", params={"format": format}, raw=True)

    def export_link(self, run_id: int, format: str = "xlsx") -> Dict[str, Any]:
        """Ссылка на выгрузку, которая открывается без ключа, — чтобы отдать человеку."""
        return self._c.request("POST", f"/runs/{int(run_id)}/export-link", params={"format": format})
