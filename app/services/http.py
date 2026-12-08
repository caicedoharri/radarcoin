import json
from collections import deque
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from email.utils import parsedate_to_datetime
from threading import Lock
from time import monotonic, sleep

import requests


class HttpError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def reject_constant(_value):
    raise ValueError


def retry_delay(value):
    if not value or len(value) > 100:
        return 0.5
    try:
        if value.isascii() and value.isdecimal():
            return min(3600, int(value))
        return min(3600, max(0, (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds()))
    except (TypeError, ValueError, OverflowError):
        return 0.5


class JsonHttp:
    def __init__(self, max_requests, *, timeout=(3, 5), max_bytes=512 * 1024, retries=1):
        self.max_requests = max_requests
        self.timeout = timeout
        self.max_bytes = max_bytes
        self.retries = retries
        self.calls = deque()
        self.lock = Lock()
        self.cooldown_until = 0

    def _reserve(self):
        with self.lock:
            now = monotonic()
            if now < self.cooldown_until:
                raise HttpError("rate_limited")
            while self.calls and now - self.calls[0] >= 10:
                self.calls.popleft()
            if len(self.calls) >= self.max_requests:
                raise HttpError("limit")
            self.calls.append(now)

    def _decode(self, response, deadline):
        body = bytearray()
        for chunk in response.iter_content(chunk_size=8192):
            if monotonic() > deadline:
                raise HttpError("timeout")
            if len(body) + len(chunk) > self.max_bytes:
                raise HttpError("too_large")
            body.extend(chunk)
        try:
            data = json.loads(body.decode("utf-8"), parse_float=Decimal, parse_constant=reject_constant)
        except (ValueError, InvalidOperation, RecursionError):
            raise HttpError("invalid_json") from None
        if not isinstance(data, (dict, list)):
            raise HttpError("invalid_json")
        return data

    def request_json(self, method, url, *, payload=None, params=None):
        deadline = monotonic() + sum(self.timeout) + 2
        try:
            with requests.Session() as session:
                session.trust_env = False
                for attempt in range(self.retries + 1):
                    remaining = deadline - monotonic()
                    if remaining <= 0:
                        raise HttpError("timeout")
                    timeout = self.timeout if attempt == 0 else tuple(
                        min(amount, remaining / 2) for amount in self.timeout
                    )
                    self._reserve()
                    with session.request(method, url, json=payload, params=params, stream=True,
                                         timeout=timeout, allow_redirects=False,
                                         headers={"Accept": "application/json", "Accept-Encoding": "identity",
                                                  "User-Agent": "Meme-Radar-AI/1.0"}) as response:
                        status = response.status_code
                        if 200 <= status < 300:
                            return self._decode(response, deadline)
                        if 300 <= status < 400:
                            raise HttpError("redirect")
                        if status != 429 and status < 500:
                            raise HttpError("http_error")
                        delay = retry_delay(response.headers.get("Retry-After")) * (2 ** attempt)
                        code = "rate_limited" if status == 429 else "upstream"
                        if status == 429:
                            with self.lock:
                                self.cooldown_until = max(self.cooldown_until, monotonic() + delay)
                    if attempt == self.retries or delay > 2 or monotonic() + delay >= deadline:
                        raise HttpError(code)
                    sleep(delay)
        except requests.Timeout:
            raise HttpError("timeout") from None
        except requests.ConnectionError as error:
            code = "timeout" if error.args and type(error.args[0]).__name__ == "ReadTimeoutError" else "network"
            raise HttpError(code) from None
        except requests.RequestException:
            raise HttpError("network") from None
