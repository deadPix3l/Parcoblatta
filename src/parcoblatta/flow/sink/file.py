
from typing import Annotated, ClassVar
from pathlib import Path
from pydantic import BaseModel, BeforeValidator, Field

from ..validators import ensure_list, build_union, ScalarCoercible, InferDescriminatorMeta

class FileSink(ScalarCoercible, Sink):
    _scalar_types: ClassVar[tuple] = (str, Path)
    path: Annotated[list[Path], BeforeValidator(ensure_list)] = Field(default_factory=list)

