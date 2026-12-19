from typing import Annotated, ClassVar, Literal
from pathlib import Path
from pydantic import BaseModel, BeforeValidator, Field

from ..validators import ensure_list, build_union, ScalarCoercible, FlowMeta


class Source(BaseModel, metaclass=FlowMeta):
    pass


class FileSource(ScalarCoercible, Source):
    _scalar_field: ClassVar[str] = "path"
    _scalar_types: ClassVar[tuple] = (str, Path)
    path: Annotated[list[Path], BeforeValidator(ensure_list)] = Field(default_factory=list)


class TextSource(ScalarCoercible, Source):
    _scalar_field: ClassVar[str] = "content"
    content: Annotated[list[str], BeforeValidator(ensure_list)] = Field(default_factory=list)


class StdinSource(Source):
    pass


class GithubSource(ScalarCoercible, Source):
    _scalar_field: ClassVar[str] = "repo"
    repo: str
    branch: str = ""
    host: str = "https://github.com/"


class GitSource(Source):
    branch: str = ""


class HttpSource(ScalarCoercible, Source):
    _scalar_field: ClassVar[str] = "url"
    url: str
    method: Literal["GET", "POST"] = "GET"
    headers: dict[str, str] = Field(default_factory=dict)


class KafkaSource(Source):
    bootstrap_servers: Annotated[list[str], BeforeValidator(ensure_list)] = Field(
        default_factory=lambda: ["kafka:9092"]
    )
    topic: str


Source = build_union(Source)
