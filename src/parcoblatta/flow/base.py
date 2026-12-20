from __future__ import annotations

from itertools import chain
from typing import Any, Iterable, Annotated
from pathlib import Path

from parcoblatta.flow.yaml_model import YamlModel
from pydantic import Field, BeforeValidator
from parcoblatta.flow.validators import ensure_list

from parcoblatta.flow.source import Source
from parcoblatta.flow.context import Context
from parcoblatta.flow.transform import Transform
from parcoblatta.flow.sink import Sink
from parcoblatta.flow.validators import InferDescriminatorMeta


def _expand(union):
    # extract the BeforeValidator normalize fn from the Annotated union
    from pydantic import BeforeValidator
    from typing import get_args
    normalize = next(a.func for a in get_args(union)[1:] if isinstance(a, BeforeValidator))
    def expand(v):
        if isinstance(v, dict):
            return [normalize({k: inner}) for k, inner in v.items()]
        if isinstance(v, list):
            return [normalize(item) for item in v]
        return ensure_list(v)
    return expand


expand_sources = _expand(Source)
expand_transforms = _expand(Transform)
expand_sinks = _expand(Sink)


class Flow(YamlModel):
    source: Annotated[list[Source], BeforeValidator(expand_sources)] = Field(default_factory=list)
    context: Annotated[list[Context], BeforeValidator(expand_sources)] = Field(default_factory=list)
    transform: Annotated[list[Transform], BeforeValidator(expand_transforms)] = Field(default_factory=list)
    sink: Annotated[list[Sink], BeforeValidator(expand_sinks)] = Field(default_factory=list)

    def _stream(self) -> Iterable[Any]:
        return chain.from_iterable(self.source)

    def run(self) -> None: ...
    def distribute(self) -> None: ...


if __name__ == "__main__":
    from rich import print

    examples = list(Path("examples/flows_1.0").rglob("*.yml"))
    for i in examples:
        try:
            print(Flow.from_yaml(i))
        except Exception as e:
            print(e)
