from typing import Annotated, ClassVar, Literal
from pathlib import Path
from pydantic import BaseModel, BeforeValidator, Field

from ..validators import ensure_list, build_union, ScalarCoercible, FlowMeta


class Source(BaseModel, metaclass=FlowMeta):
    pass


class StdinSource(Source):
    pass


Source = build_union(Source)
