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
    """ yields the response text from each `url` """
    model_config = ConfigDict(extra='allow')

    url: AutoList[str]
    method: Literal["GET", "POST"] = "GET"
    skip_error: bool = True
    """ never raises: failed requests (connection, DNS, timeout, bad URL) are logged and dropped; 4xx/5xx responses are logged and dropped, or passed on with `skip_error: false` """

    def read(self):
        for url in self.url:
            try:
                response = httpx.request(self.method, url, **self.model_extra)
            except (httpx.HTTPError, httpx.InvalidURL) as e:
                logger.warning("[%s] %s failed: %s", self.method, url, e)
                continue
            if response.is_error and self.skip_error:
                logger.warning("[%s] %s returned %s", self.method, url, response.status_code)
                continue
            response_dict = {
                "status_code": response.status_code,
                "url": str(response.url),
                "elapsed": response.elapsed,
            }

            yield Record(response.text, response_dict)


