from typing import Annotated, ClassVar, Literal
from pathlib import Path
from pydantic import BaseModel, BeforeValidator, Field

from ..validators import ensure_list, build_union, ScalarCoercible, InferDescriminatorMeta
from .base import Source

class GithubSource(ScalarCoercible, Source):
    repo: str
    branch: str = ""
    host: str = "https://github.com/"


class GitSource(Source):
    branch: str = ""
