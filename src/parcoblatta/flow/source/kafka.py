
from typing import Annotated, ClassVar, Literal
from pathlib import Path
from pydantic import BaseModel, BeforeValidator, Field

from ..validators import ensure_list, build_union, ScalarCoercible, InferDescriminatorMeta
from .base import Source

class KafkaSource(Source):
    bootstrap_servers: Annotated[list[str], BeforeValidator(ensure_list)] = Field(
        default_factory=lambda: ["kafka:9092"]
    )
    topic: str

