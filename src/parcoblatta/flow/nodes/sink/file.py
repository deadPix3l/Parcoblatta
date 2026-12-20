
from typing import Annotated, ClassVar
from pathlib import Path
from pydantic import BaseModel, BeforeValidator, Field

from ..validators import AutoList, build_union, ScalarCoercible, InferDescriminatorMeta

class FileSink(ScalarCoercible, Sink):
    path: AutoList[Path] = Field(default_factory=list)

