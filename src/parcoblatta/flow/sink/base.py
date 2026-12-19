from typing import Annotated, ClassVar
from pathlib import Path
from pydantic import BaseModel, BeforeValidator, Field

from ..validators import ensure_list, build_union, ScalarCoercible, FlowMeta


class Sink(BaseModel, metaclass=FlowMeta):
    pass


class FileSink(ScalarCoercible, Sink):
    _scalar_field: ClassVar[str] = "path"
    _scalar_types: ClassVar[tuple] = (str, Path)
    path: Annotated[list[Path], BeforeValidator(ensure_list)] = Field(default_factory=list)


class StdoutSink(Sink):
    pass


class KafkaSink(Sink):
    bootstrap_servers: Annotated[list[str], BeforeValidator(ensure_list)] = Field(
        default_factory=lambda: ["kafka:9092"]
    )
    topic: str
    client_id: str = "parcoblatta"


class GitSink(Sink):
    branch: str = ""
    commit_message: str = ""
    push: bool = False


Sink = build_union(Sink)
