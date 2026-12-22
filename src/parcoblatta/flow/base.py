from __future__ import annotations

from typing import Annotated
from pydantic import Field, BeforeValidator

from parcoblatta.flow.validators import ensure_list
from parcoblatta.flow.base_models.yaml import YamlModel
from parcoblatta.flow.nodes import (
    Source,
    Transform,
    Sink,
)


class Flow(YamlModel):
    source:     Annotated[
                    list[Source],
                    BeforeValidator(ensure_list)
                ]
    context:    Annotated[
                    list[Source],
                    BeforeValidator(ensure_list)
                ]     = Field(default_factory=list)
    transform:  Annotated[
                    list[Transform],
                    BeforeValidator(ensure_list)
                ]  = Field(default_factory=list)
    sink:       Annotated[
                    list[Sink],
                    BeforeValidator(ensure_list)
                ]

    def run(self) -> None:
        pass
