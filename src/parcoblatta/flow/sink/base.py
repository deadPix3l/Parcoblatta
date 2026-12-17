from typing import Annotated
from pathlib import Path
from pydantic import BaseModel, BeforeValidator, Field
from ..generic import Kafka

class Sink(BaseModel):
    file: Annotated[
            list[Path],
            BeforeValidator(ensure_list)
    ] = Field(default_factory=list)
    kafka: Kafka | None = None
    stdout: bool = False
