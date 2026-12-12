"""Приём вебхука Monitora во Flask: подпись проверяется до разбора JSON."""
import os

from flask import Flask, abort, request

from monitora import WebhookError, webhooks

app = Flask(__name__)
SECRET = os.environ["MONITORA_WEBHOOK_SECRET"]  # whsec_… из кабинета


@app.post("/monitora")
def monitora_webhook():
    try:
        event = webhooks.verify(request.get_data(), request.headers.get(webhooks.HEADER), SECRET)
    except WebhookError:
        abort(400)

    if event["type"] == "run.completed":
        snapshot = event["data"]["snapshot"]
        changes = snapshot.get("changes") or {}
        print(f"Срез №{snapshot['number']}: новых {changes.get('appeared', 0)}, подешевели {changes.get('cheaper', 0)}")
        # тяжёлую работу — в свою очередь: отвечать нужно за 10 секунд
    return "", 204
