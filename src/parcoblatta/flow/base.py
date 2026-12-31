from __future__ import annotations

import logging
from contextlib import ExitStack
from itertools import chain
from typing import Any
from collections.abc import Iterable

from pydantic import BaseModel, Field

from parcoblatta.flow.base_models.yaml import YamlModel
from parcoblatta.flow.failures import Failures, attempt, collect
from parcoblatta.flow.nodes import Node

logger = logging.getLogger(__name__)

class Message(BaseModel):
    pre: str = ""
    post: str = ""

class Flow(YamlModel):
    source:     Node.section("source")
    transform:  Node.section("transform") = Field(default_factory=list)
    sink:       Node.section("sink")
    # where failed records go, as `{node, error, content, meta}`
    errors:     Node.section("sink") = Field(default_factory=list)
    # stop once one node fails this many times in a row; None (`null`) never stops
    max_consecutive_failures: int | None = Field(default=10, ge=1)

    messages: Message = Message()

    def _stream(self) -> Iterable[Any]:
        return chain.from_iterable(s.read() for s in self.source)

    def run(self) -> int:
        """ pull one record at a time: source -> each transform -> every sink

        A record that fails is logged, written to `errors` and skipped. Returns the number of
        failures. Raises `FlowStopped` after `max_consecutive_failures`; an error in a source, or
        in opening a sink, is raised as is.
        """
        if self.messages.pre:
            print(self.messages.pre)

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
            failures = Failures([stack.enter_context(s) for s in self.errors], self.max_consecutive_failures)
            sinks = [stack.enter_context(s) for s in self.sink]
            try:
                with collect(failures):
                    for record in records:
                        before = failures.total
                        for s in sinks:
                            with attempt(s, record):
                                s.write_record(record)
                        count += failures.total == before
            finally:
                logger.info("wrote %d record(s) to %d sink(s)", count, len(sinks))
                if failures.total:
                    logger.error("%d failure(s)", failures.total)

        if self.messages.post:
            print(self.messages.post)

        return failures.total

