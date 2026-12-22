from __future__ import annotations

from typing import Annotated
from pydantic import Field, BeforeValidator

from parcoblatta.flow.validators import AutoList
from parcoblatta.flow.base_models.yaml import YamlModel
from parcoblatta.flow.nodes import (
    Source,
    Transform,
    Sink,
)


class Flow(YamlModel):
    source:     AutoList[Source]
    context:    AutoList[Source]     = Field(default_factory=list)
    transform:  AutoList[Transform]  = Field(default_factory=list)
    sink:       AutoList[Sink]

    def run(self) -> None:
        pass
