from typing import Annotated
from pydantic import (
    BaseModel,
    BeforeValidator,
    Field,
)
from pathlib import Path

from ..validators.list import ensure_list

class TextFiles(BaseModel):
    text: Annotated[
            list[str],
            BeforeValidator(ensure_list)
    ] = Field(default_factory=list)
    file: Annotated[
            list[Path],
            BeforeValidator(ensure_list)
    ] = Field(default_factory=list)
