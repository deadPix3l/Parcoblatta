from typing import Annotated, ClassVar, Literal
from pydantic import BaseModel, BeforeValidator, Field

from ..validators import ensure_list, build_union, ScalarCoercible, FlowMeta


class Transform(BaseModel, metaclass=FlowMeta):
    pass


Transform = build_union(Transform)
