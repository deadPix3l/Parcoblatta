
from typing import Annotated, ClassVar
from pathlib import Path
from pydantic import BaseModel, BeforeValidator, Field

from ..validators import ensure_list, build_union, ScalarCoercible, InferDescriminatorMeta

class GitSink(Sink):
    branch: str = ""
    commit_message: str = ""
    push: bool = False

