
from typing import Annotated, ClassVar, Literal
from pathlib import Path
from pydantic import BaseModel, BeforeValidator, Field

from ..validators import ensure_list, build_union, ScalarCoercible, InferDescriminatorMeta
from .base import Source

class HttpSource(ScalarCoercible, Source):
    url: str
    method: Literal["GET", "POST"] = "GET"
    headers: dict[str, str] = Field(default_factory=dict)

