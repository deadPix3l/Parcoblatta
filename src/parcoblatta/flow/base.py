from __future__ import annotations

from itertools import chain
from typing import Any, Iterable, Annotated
from pathlib import Path

from parcoblatta.flow.base_models.yaml import YamlModel
from pydantic import Field, BeforeValidator

from parcoblatta.flow import (
    Source,
    Transform,
    Sink,
    AutoList,
)

class Flow(YamlModel):
    source:     AutoList[Source]
    context:    AutoList[Source]    = Field(default_factory=list)
    transform:  AutoList[Transform] = Field(default_factory=list)
    sink:       AutoList[Sink]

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
