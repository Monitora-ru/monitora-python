# Monitora — Python SDK для данных Авито

**[English version below](#english)**

> **[Monitora](https://www.monitora.ru/)** — парсинг, мониторинг и аналитика объявлений Авито, с API и подключением к ChatGPT и Claude. Сбор выдачи и карточек в браузере, слежение за ценами по расписанию, анализ конкурентов и магазинов с отзывами, выгрузка в Excel и Google Таблицы.

Клиент [Monitora API](https://www.monitora.ru/api/): объявления, цены, продавцы, спрос, продвижение и магазины конкурентов на Авито — с уже посчитанной аналитикой и слежением по расписанию.

- без зависимостей, только стандартная библиотека, Python 3.10+;
- страницы списков листаются сами;
- повторы при `429` и `503` по заголовку `Retry-After`;
- запуск сбора с ключом идемпотентности: обрыв связи не запустит второй сбор;
- `runs.wait()` — дождаться готового сбора;
- проверка подписи вебхуков.

## Установка

```bash
pip install git+https://github.com/Monitora-ru/monitora-python
```

Ключ выпускается в кабинете Monitora, раздел «AI-агенты и API». API открыт на тарифах Pro и Business и в пробный период.

```bash
export MONITORA_API_KEY=mk_live_…
```

## Пример

```python
from monitora import Monitora

m = Monitora()

kazan = m.locations.find("Казань")[0]
request = dict(query="iPhone 16 128", locations=[kazan["id"]], listings=200, localFirst=True)

print(m.runs.estimate(**request))          # сколько спишется с дневного лимита
run = m.runs.wait(m.runs.create(**request)["id"])

prices = m.runs.analytics(run["id"], "prices")
for item in m.runs.listings(run["id"], filter="cheap"):
    print(item["price"], item["title"], item["url"])
```

Полностью — [examples/price_check.py](examples/price_check.py).

## Что есть

| | |
|---|---|
| Аккаунт | `m.me()`, `m.usage(date_from=…, date_to=…)` |
| Справочники | `m.locations.find(q)`, `m.locations.get(id)` (метро, районы), `m.categories.find(q)`, `m.categories.filters(slug)` |
| Сборы | `m.runs.create(**req)`, `estimate`, `get`, `wait`, `list`, `cancel`, `delete`, `repeat`, `watch` |
| Результаты | `m.runs.listings(id, filter=…, sort=…, q=…, price_min=…, price_max=…)`, `listing(id, item_id)`, `reviews(id, …)`, `analytics(id, section)` |
| Выгрузка | `m.runs.export(id, "xlsx" \| "csv" \| "json")` → байты, `m.runs.export_link(id)` → ссылка без ключа |
| Вебхуки | `monitora.webhooks.verify(body, header, secret)` → событие |

Отборы объявлений: `cheap` (дешевле похожих), `expensive`, `fresh` (свежие), `demand`, `cut` (снизили цену), `raise`, `up`, `down` (место в выдаче), `gone` (ушли), `promoted`, `shops`, `private`, `chances`.

Разделы аналитики: `summary`, `prices`, `sellers`, `demand`, `promotion`, `cities`, `opportunities`, `reviews`, `changes`.

## Слежение и вебхуки

```python
m.runs.watch(run["id"], kind="daily", at="09:00")       # каждый день в 9:00 по Москве
m.runs.watch(run["id"], kind="hours", every_hours=6)    # каждые 6 часов
```

После каждого прохода на ваш адрес приходит вебхук `run.completed` с изменениями и ссылками на файлы. Проверка подписи — [examples/webhook_flask.py](examples/webhook_flask.py):

```python
from monitora import webhooks

event = webhooks.verify(raw_body, headers["X-Monitora-Signature"], "whsec_…")
```

## Ошибки

Все ошибки — `MonitoraError` с устойчивым `code` и понятным `detail`:

```python
from monitora import MonitoraError

try:
    m.runs.create(query="диван", listings=5000)
except MonitoraError as e:
    if e.code == "limit_exceeded":
        print(e.limit)     # {'kind': 'listings', 'period': 'day', 'left': 1200, 'requested': 5000}
    else:
        raise
```

## Ссылки

[Документация API](https://www.monitora.ru/api/) · [OpenAPI](https://app.monitora.ru/api/v1/openapi.json) · [MCP-сервер для ChatGPT и Claude](https://github.com/Monitora-ru/monitora-mcp) · [JavaScript и TypeScript SDK](https://github.com/Monitora-ru/monitora-js)

Monitora не аффилирована с Авито. Лицензия SDK — MIT.

---

## English

> **[Monitora](https://www.monitora.ru/en/avito-mcp/)** — Avito scraping, monitoring and analytics, with an API and ChatGPT and Claude connectors.

Python client for the [Monitora API](https://www.monitora.ru/en/avito-mcp/): listings, prices, sellers, demand, paid promotion and competitor shops on **Avito**, Russia's largest classifieds marketplace — with analytics already computed and scheduled snapshots.

No dependencies (standard library only, Python 3.10+), automatic pagination, retries on `429`/`503` honoring `Retry-After`, idempotency keys when starting runs, `runs.wait()`, and webhook signature verification.

```bash
pip install git+https://github.com/Monitora-ru/monitora-python
export MONITORA_API_KEY=mk_live_…
```

```python
from monitora import Monitora

m = Monitora()
city = m.locations.find("Казань")[0]
run = m.runs.wait(m.runs.create(query="iPhone 16 128", locations=[city["id"]], listings=200)["id"])
print(m.runs.analytics(run["id"], "prices"))
for item in m.runs.listings(run["id"], filter="cheap"):
    print(item["price"], item["title"])
```

Errors raise `MonitoraError` with a stable `code` (`limit_exceeded`, `validation_failed`, `not_found`, …). Data and error messages are in Russian. Monitora is not affiliated with Avito. MIT license.
