from typing import Annotated, ClassVar
from pathlib import Path
from pydantic import BaseModel, BeforeValidator, Field

from ..validators import ensure_list, build_union, ScalarCoercible, InferDescriminatorMeta


class Sink(BaseModel, metaclass=InferDescriminatorMeta):
    pass


class StdoutSink(Sink):
    pass



Sink = build_union(Sink)
