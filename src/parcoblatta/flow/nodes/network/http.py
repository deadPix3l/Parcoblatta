import json
from dataclasses import replace
from typing import Literal

import httpx
from pydantic import ConfigDict

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.failures import attempt
from parcoblatta.flow.record import Record
from parcoblatta.flow.validators.list import AutoList

from ..base import Node


class HttpNode(ScalarModel, Node):
    """ request each `url`: read the responses, or send it each record's content

    Source: yields the response text; `method` defaults to GET.
    Transform: sends the content as the request body; each url's response text becomes a record.
    Sink: sends the content as the request body; the response is discarded.

    When sending, `method` defaults to POST, and content that isn't `str` or `bytes` is sent as
    JSON. A failed request, or a 4xx/5xx response unless `skip_error: false`, is a failure of that
    record (as a source, of that url). Other options (`headers`, `params`, `timeout`, ...) are passed to `httpx.request`.
    """
    model_config = ConfigDict(extra='allow')

    url: AutoList[str]
    method: Literal["GET", "POST", "PUT", "PATCH"] | None = None
    skip_error: bool = True

    def _request(self, method: str, url: str, **kwargs) -> Record:
        response = httpx.request(method, url, **(self.model_extra | kwargs))
        if response.is_error and self.skip_error:
            response.raise_for_status()
        return Record(response.text, {
            "status_code": response.status_code,
            "url": str(response.url),
            "elapsed": response.elapsed,
        })

    def _send(self, content):
        headers = httpx.Headers(self.model_extra.get("headers"))
        if not isinstance(content, (str, bytes)):
            content = json.dumps(content, default=str)
            headers.setdefault("Content-Type", "application/json")
        errors = []
        for url in self.url:
            try:
                response = self._request(self.method or "POST", url, content=content, headers=headers)
            except (httpx.HTTPError, httpx.InvalidURL) as e:
                errors.append(e)  # the other urls still get the content
            else:
                yield response
        if len(errors) > 1:
            raise ExceptionGroup("; ".join(map(str, errors)), errors)
        if errors:
            raise errors[0]

    def read(self):
        for url in self.url:
            with attempt(self, Record(None, {"url": url})):
                yield self._request(self.method or "GET", url)

    def transform_record(self, record):
        for response in self._send(record.content):
            yield replace(response, meta={**record.meta, **response.meta})

    def write(self, record):
        for _ in self._send(record):
            pass
