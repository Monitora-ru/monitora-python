"""Проверка вебхуков Monitora.

Заголовок ``X-Monitora-Signature: t=<время>,v1=<подпись>``, где подпись —
HMAC-SHA256 на секрете адреса от строки ``"<t>.<сырое тело>"``.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any, Dict, Optional, Union

from ._errors import WebhookError

HEADER = "X-Monitora-Signature"


def verify(
    body: Union[bytes, str],
    header: Optional[str],
    secret: str,
    *,
    tolerance: int = 300,
    now: Optional[float] = None,
) -> Dict[str, Any]:
    """Проверить подпись и вернуть событие.

    ``body`` — тело запроса как пришло, до разбора JSON. Запросы старше
    ``tolerance`` секунд отклоняются: перехваченный запрос нельзя прислать
    повторно.

    >>> event = verify(request.body, request.headers["X-Monitora-Signature"], "whsec_…")
    >>> event["type"]
    'run.completed'
    """
    raw = body.encode("utf-8") if isinstance(body, str) else body
    if not header:
        raise WebhookError("Нет заголовка X-Monitora-Signature")

    parts = dict(p.split("=", 1) for p in header.split(",") if "=" in p)
    stamp, signature = parts.get("t", ""), parts.get("v1", "")
    if not stamp.isdigit() or not signature:
        raise WebhookError("Заголовок подписи не разобрать")
    if abs((now if now is not None else time.time()) - int(stamp)) > tolerance:
        raise WebhookError("Запрос старше допустимого — возможно, повтор перехваченного")

    expected = hmac.new(secret.encode("utf-8"), stamp.encode("ascii") + b"." + raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise WebhookError("Подпись не сходится: проверьте секрет адреса")

    return json.loads(raw)
