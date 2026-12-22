from __future__ import annotations

import logging
from contextlib import ExitStack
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

logger = logging.getLogger(__name__)

Sources = build_union_list(Source)
Transforms = build_union_list(Transform)
Sinks = build_union_list(Sink)

class Flow(YamlModel):
    source:     Sources
    context:    Sources     = Field(default_factory=list)
    transform:  Transforms  = Field(default_factory=list)
    sink:       Sinks

    def _stream(self) -> Iterable[Any]:
        return chain.from_iterable(s.read() for s in self.source)

    def run(self) -> None:
        """ pull one record at a time: source -> each transform -> every sink """
        logger.info(
            "running flow: %s",
            " -> ".join(
                ", ".join(type(n).__name__ for n in nodes)
                for nodes in (self.source, self.transform, self.sink) if nodes
            ),
        )
        count = 0
        records = self._stream()
        for t in self.transform:
            records = t.stream(records)
        with ExitStack() as stack:
            sinks = [stack.enter_context(s) for s in self.sink]
            try:
                for record in records:
                    for s in sinks:
                        s.write({**record.meta, "content": record.content} if s.meta else record.content)
                    count += 1
            finally:
                logger.info("wrote %d record(s) to %d sink(s)", count, len(sinks))

    def distribute(self) -> None: ...

