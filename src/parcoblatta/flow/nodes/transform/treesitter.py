from pydantic import Field

from parcoblatta.flow.validators.list import AutoList
from .base import Transform

class TreeSitterTransform(Transform):
    query: AutoList[str] = Field(default_factory=list)
    file: AutoList[str] = Field(default_factory=list)
