from __future__ import annotations

from pydantic import Field

from parcoblatta.flow.base_models.yaml import YamlModel
from parcoblatta.flow.validators import build_union_list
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

    def run(self) -> None:
        pass
