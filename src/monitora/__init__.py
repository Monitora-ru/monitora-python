"""Monitora — Python SDK для данных Авито: объявления, цены, конкуренты, спрос."""

__version__ = "0.1.0"

from ._client import Client  # noqa: E402
from ._errors import MonitoraError, WebhookError  # noqa: E402
from . import webhooks  # noqa: E402

Monitora = Client

__all__ = ["Monitora", "Client", "MonitoraError", "WebhookError", "webhooks", "__version__"]
