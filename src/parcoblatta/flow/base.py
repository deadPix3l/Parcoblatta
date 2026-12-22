from __future__ import annotations

from pydantic import Field

from parcoblatta.flow.base_models.yaml import YamlModel
from parcoblatta.flow.nodes import (
    Source,
    Transform,
    Sink,
)


class Flow(YamlModel):
    source:     list[Source]
    context:    list[Source]     = Field(default_factory=list)
    transform:  list[Transform]  = Field(default_factory=list)
    sink:       list[Sink]

    def run(self) -> None:
        pass
