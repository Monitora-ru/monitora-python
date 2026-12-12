import hashlib
import hmac
import io
import json
import unittest
from email.message import Message
from unittest import mock
from urllib.error import HTTPError

from monitora import Monitora, MonitoraError, WebhookError, webhooks


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def ok(payload):
    return Response(json.dumps(payload).encode())


def error(status, payload, headers=None):
    msg = Message()
    for k, v in (headers or {}).items():
        msg[k] = v
    return HTTPError("https://x", status, "err", msg, io.BytesIO(json.dumps(payload).encode()))


class ClientTest(unittest.TestCase):
    def setUp(self):
        self.m = Monitora("mk_live_test", max_retries=2)
        patcher = mock.patch("monitora._client.urlopen")
        self.urlopen = patcher.start()
        self.addCleanup(patcher.stop)
        sleep = mock.patch("monitora._client.time.sleep")
        self.sleep = sleep.start()
        self.addCleanup(sleep.stop)

    def sent(self, i=0):
        return self.urlopen.call_args_list[i][0][0]

    def test_ключ_и_заголовки(self):
        self.urlopen.return_value = ok({"object": "account"})
        self.m.me()
        req = self.sent()
        self.assertEqual(req.get_header("Authorization"), "Bearer mk_live_test")
        self.assertTrue(req.full_url.endswith("/api/v1/me"))

    def test_без_ключа_понятная_ошибка(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(MonitoraError) as e:
                Monitora()
        self.assertEqual(e.exception.code, "missing_key")

    def test_запуск_сбора_с_ключом_идемпотентности_и_без_пустых_полей(self):
        self.urlopen.return_value = ok({"id": 1, "status": "queued"})
        self.m.runs.create(query="iPhone 16", locations=[650400], listings=200, sort=None)
        req = self.sent()
        self.assertEqual(req.get_method(), "POST")
        self.assertTrue(req.get_header("Idempotency-key"))
        self.assertEqual(json.loads(req.data), {"query": "iPhone 16", "locations": [650400], "listings": 200})

    def test_страницы_листаются_сами(self):
        self.urlopen.side_effect = [
            ok({"data": [{"id": 1}, {"id": 2}], "nextCursor": "abc"}),
            ok({"data": [{"id": 3}], "nextCursor": None}),
        ]
        ids = [x["id"] for x in self.m.runs.listings(5, filter="cheap", price_min=1000)]
        self.assertEqual(ids, [1, 2, 3])
        self.assertIn("filter=cheap", self.sent(0).full_url)
        self.assertIn("priceMin=1000", self.sent(0).full_url)
        self.assertIn("cursor=abc", self.sent(1).full_url)

    def test_429_повторяется_по_retry_after(self):
        self.urlopen.side_effect = [
            error(429, {"code": "rate_limited", "detail": "Подождите"}, {"Retry-After": "7"}),
            ok({"object": "account"}),
        ]
        self.m.me()
        self.sleep.assert_called_once_with(7.0)

    def test_ошибка_api_несёт_код_и_лимит(self):
        self.urlopen.side_effect = error(
            402, {"code": "limit_exceeded", "detail": "Лимит на сегодня исчерпан",
                  "limit": {"kind": "listings", "period": "day", "left": 0, "requested": 500}},
        )
        with self.assertRaises(MonitoraError) as e:
            self.m.runs.create(query="x", listings=500)
        self.assertEqual(e.exception.code, "limit_exceeded")
        self.assertEqual(e.exception.limit["period"], "day")
        self.assertEqual(e.exception.status, 402)

    def test_ожидание_сбора(self):
        self.urlopen.side_effect = [ok({"id": 9, "status": "running"}), ok({"id": 9, "status": "done"})]
        self.assertEqual(self.m.runs.wait(9, poll=5)["status"], "done")

    def test_сорвавшийся_сбор_это_исключение(self):
        self.urlopen.return_value = ok({"id": 9, "status": "failed", "note": "Авито не ответил"})
        with self.assertRaises(MonitoraError) as e:
            self.m.runs.wait(9)
        self.assertEqual(e.exception.code, "run_failed")


class WebhookTest(unittest.TestCase):
    secret = "whsec_test"
    body = b'{"type":"run.completed","data":{"run":{"id":1}}}'

    def sign(self, t, body=None):
        mac = hmac.new(self.secret.encode(), f"{t}.".encode() + (body or self.body), hashlib.sha256).hexdigest()
        return f"t={t},v1={mac}"

    def test_верная_подпись(self):
        event = webhooks.verify(self.body, self.sign(1000), self.secret, now=1010)
        self.assertEqual(event["type"], "run.completed")

    def test_чужое_тело_отклоняется(self):
        with self.assertRaises(WebhookError):
            webhooks.verify(self.body + b" ", self.sign(1000), self.secret, now=1010)

    def test_старый_запрос_отклоняется(self):
        with self.assertRaises(WebhookError):
            webhooks.verify(self.body, self.sign(1000), self.secret, now=2000)


if __name__ == "__main__":
    unittest.main()
