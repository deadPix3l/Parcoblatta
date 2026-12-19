from typing import Annotated, ClassVar, Literal
from pydantic import BaseModel, BeforeValidator, Field

from ..validators import ensure_list, build_union, ScalarCoercible, FlowMeta


class Transform(BaseModel, metaclass=FlowMeta):
    pass


class TreesitterTransform(Transform):
    language: str = "python"
    query: Annotated[list[str], BeforeValidator(ensure_list)] = Field(default_factory=list)


class LlmTransform(ScalarCoercible, Transform):
    _scalar_field: ClassVar[str] = "prompt"
    model: str = "gpt-4o"
    prompt: str = ""


class JqTransform(ScalarCoercible, Transform):
    _scalar_field: ClassVar[str] = "filter"
    filter: str


class GrepTransform(ScalarCoercible, Transform):
    _scalar_field: ClassVar[str] = "pattern"
    pattern: str
    flags: str = ""


class SubprocessTransform(ScalarCoercible, Transform):
    _scalar_field: ClassVar[str] = "command"
    command: str


Transform = build_union(Transform)
