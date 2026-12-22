from __future__ import annotations

from typing import Any, Iterable
from pydantic import Field

from parcoblatta.flow.base_models.yaml import YamlModel

class Flow(YamlModel):
    source:     dict[str, Any] # Mock for now, build Source class
    context:    dict[str, Any] | None = None # Mock for now, build Context class
    transform:  dict[str, Any] | None = None # Mock for now, build Transform class
    sink:       dict[str, Any] # Mock for now, build Sink class

    def run(self) -> None:
        pass

