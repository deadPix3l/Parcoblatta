
from typing import Literal
from pydantic import Field

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.validators.list import AutoList
from .base import Source

class HttpSource(ScalarModel, Source):
    url: AutoList[str]
    method: Literal["GET", "POST"] = "GET"
    headers: dict[str, str] = Field(default_factory=dict)

