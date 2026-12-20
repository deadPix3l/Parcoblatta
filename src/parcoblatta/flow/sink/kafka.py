from typing import Annotated, ClassVar
from pathlib import Path
from pydantic import BaseModel, BeforeValidator, Field

from ..validators import ensure_list, build_union, ScalarCoercible, InferDescriminatorMeta

class KafkaSink(Sink):
    bootstrap_servers: Annotated[list[str], BeforeValidator(ensure_list)] = Field(
        default_factory=lambda: ["kafka:9092"]
    )
    topic: str
    client_id: str = "parcoblatta"
