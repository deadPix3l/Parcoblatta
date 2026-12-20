from __future__ import annotations

from itertools import chain
from typing import Any, Iterable
from pydantic import Field

from parcoblatta.flow.base_models.yaml import YamlModel
from parcoblatta.flow.validators import build_union_list
# importing nodes registers every Source/Transform/Sink subclass
from parcoblatta.flow.nodes import (
    Source,
    Transform,
    Sink,
)

Sources = build_union_list(Source)
Transforms = build_union_list(Transform)
Sinks = build_union_list(Sink)

class Flow(YamlModel):
    source:     Sources
    context:    Sources     = Field(default_factory=list)
    transform:  Transforms  = Field(default_factory=list)
    sink:       Sinks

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
            print(f"----------- {i!s} ----------")
            print(Flow.from_yaml(i))
        except Exception as e:
            print(e)
