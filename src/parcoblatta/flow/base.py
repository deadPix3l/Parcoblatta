from __future__ import annotations

from itertools import chain
from typing import Any, Iterable
from pathlib import Path

from .generic.file import TextFiles
from .yaml import YamlModel

from . import (
    Source,
    Context,
    Transform,
    Sink,
)

class Flow(YamlModel):
    source: Source
    transform: Transform
    sink: Sink
    context: Context | None = None

    def _stream(self) -> Iterable[Any]:
        return chain.from_iterable(self.source)

    def run(self) -> None: ...
    def distribute(self) -> None: ...
