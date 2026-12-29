import json
import logging
from dataclasses import replace
from typing import Literal

import httpx
from pydantic import ConfigDict

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.record import Record
from parcoblatta.flow.validators.list import AutoList

from ..base import Node

logger = logging.getLogger(__name__)

class HttpNode(ScalarModel, Node):
    """ request each `url`: read the responses, or send it each record's content

    Source: yields the response text; `method` defaults to GET.
    Transform: sends the content as the request body; each url's response text becomes a record.
    Sink: sends the content as the request body; the response is discarded.

    When sending, `method` defaults to POST, and content that isn't `str` or `bytes` is sent as
    JSON. Other options (`headers`, `params`, `timeout`, ...) are passed to `httpx.request`.
    """
    model_config = ConfigDict(extra='allow')

    url: AutoList[str]
    method: Literal["GET", "POST", "PUT", "PATCH"] | None = None
    skip_error: bool = True
    """ never raises: failed requests (connection, DNS, timeout, bad URL) are logged and dropped; 4xx/5xx responses are logged and dropped, or passed on with `skip_error: false` """

    def _request(self, method, **kwargs):
        for url in self.url:
            try:
                response = httpx.request(method, url, **(self.model_extra | kwargs))
            except (httpx.HTTPError, httpx.InvalidURL) as e:
                logger.warning("[%s] %s failed: %s", method, url, e)
                continue
            if response.is_error:
                logger.warning("[%s] %s returned %s", method, url, response.status_code)
                if self.skip_error:
                    continue
            response_dict = {
                "status_code": response.status_code,
                "url": str(response.url),
                "elapsed": response.elapsed,
            }

            yield Record(response.text, response_dict)

    def _send(self, content):
        headers = httpx.Headers(self.model_extra.get("headers"))
        if not isinstance(content, (str, bytes)):
            content = json.dumps(content, default=str)
            headers.setdefault("Content-Type", "application/json")
        yield from self._request(self.method or "POST", content=content, headers=headers)

    def read(self):
        yield from self._request(self.method or "GET")

    def transform_record(self, record):
        for response in self._send(record.content):
            yield replace(response, meta={**record.meta, **response.meta})

    def write(self, record):
        for _ in self._send(record):
            pass
