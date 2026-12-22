import logging
from typing import Literal
from pydantic import Field, ConfigDict

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.validators.list import AutoList
from parcoblatta.flow.record import Record
from .base import Source

import httpx

logger = logging.getLogger(__name__)
class HttpSource(ScalarModel, Source):
    model_config = ConfigDict(extra='allow')

    url: AutoList[str]
    method: Literal["GET", "POST"] = "GET"

    def read(self):
        for url in self.url:
            try:
                response = httpx.request(self.method, url, **self.model_extra)
            except (httpx.HTTPError, httpx.InvalidURL) as e:
                logger.warning("[%s] %s failed: %s", self.method, url, e)
                continue

            response_dict = {
                "status_code": response.status_code,
                "url": str(response.url),
                "elapsed": response.elapsed,
            }

            yield Record(response.text, response_dict)


