"""Сколько стоит товар на Авито: медиана и самые выгодные предложения.

    MONITORA_API_KEY=mk_live_... python price_check.py "iPhone 16 128" Казань
"""
import sys

from monitora import Monitora

query, city = sys.argv[1], sys.argv[2]
m = Monitora()

place = m.locations.find(city)[0]
request = dict(query=query, locations=[place["id"]], listings=200, localFirst=True)
print("Спишется объявлений:", m.runs.estimate(**request)["listings"])

run = m.runs.wait(m.runs.create(**request)["id"])
prices = m.runs.analytics(run["id"], "prices")["analytics"]["kpi"]
print(f"{place['name']}, «{query}»: медиана {prices['median']:,} ₽, половина — от {prices['q25']:,} до {prices['q75']:,} ₽".replace(",", " "))

print("\nДешевле похожих:")
for i, item in enumerate(m.runs.listings(run["id"], filter="cheap", limit=5)):
    if i == 5:
        break
    print(f"  {item['price']:>9,} ₽  {item['title']}  {item['url']}".replace(",", " "))
