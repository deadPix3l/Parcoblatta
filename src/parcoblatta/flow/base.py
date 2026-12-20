from __future__ import annotations

from itertools import chain
from typing import Any, Iterable
from pydantic import Field

from parcoblatta.flow.base_models.yaml import YamlModel
from parcoblatta.flow.validators import AutoList
from parcoblatta.flow.nodes import (
    Source,
    Transform,
    Sink,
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
    from pathlib import Path

    examples = list(Path("examples/flows_1.0").rglob("*.yml"))
    for i in examples:
        try:
            print(Flow.from_yaml(i))
        except Exception as e:
            print(e)
