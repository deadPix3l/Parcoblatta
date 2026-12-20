
from typing import Annotated, ClassVar, Literal
from pydantic import BaseModel, BeforeValidator, Field

from ..validators import ensure_list, build_union, ScalarCoercible, InferDescriminatorMeta


class LlmTransform(ScalarCoercible, Transform):
    prompt: str = ""
    model: str = "gpt-4o"
