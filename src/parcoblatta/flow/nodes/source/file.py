
from typing import Annotated, ClassVar, Literal
from pathlib import Path
from pydantic import BaseModel, BeforeValidator, Field

from ..validators import ensure_list, build_union, ScalarCoercible, InferDescriminatorMeta
from .base import Source

class FileSource(ScalarCoercible, Source):
    path: Annotated[
            list[Path],
            BeforeValidator(ensure_list)
        ] = Field(default_factory=list)


class TextSource(ScalarCoercible, Source):
    content: Annotated[
            list[str],
            BeforeValidator(ensure_list)
        ] = Field(default_factory=list)
