from collections import deque
from typing import Any

from pydantic import ConfigDict, Field

from parcoblatta.flow.failures import attempt

from ..base import Node
from .filter import FilterNode


def route(node, records, pick, transforms):
    """ stream each record through `transforms[pick(record)]`, one stream per branch """
    records = iter(records)
    waiting = [deque() for _ in transforms]
    branches = {}

    def read() -> bool:
        """ queue the next record for its branch; False at the end """
        for record in records:
            side = None
            with attempt(node, record):
                side = pick(record)
            if side in branches:  # else the condition raised, or it has stopped early, e.g. `limit`
                waiting[side].append(record)
            return True
        return False

    def feed(side):
        while waiting[side] or read():
            if waiting[side]:
                yield waiting[side].popleft()

    for side, steps in enumerate(transforms):
        branches[side] = feed(side)
        for t in steps:
            branches[side] = t.stream(branches[side])
    try:
        while branches:
            # read here first, so a branch only looks past its own record if it needs more
            if not any(waiting):
                read()
            side = next((s for s in branches if waiting[s]), next(iter(branches)))
            for record in branches[side]:
                yield record
                break
            else:
                del branches[side]
                waiting[side].clear()
    finally:
        # the closures above are a reference cycle: close now, so a `sink` inside is flushed
        for branch in branches.values():
            branch.close()


class IfNode(FilterNode):
    """ run the `then` transforms on records for which `condition` is true, `else` on the rest

    `condition` is a jinja expression, as in `filter`. Without `else`, the rest pass unchanged:
        if: {condition: content.text | length > 2000, then: [llm: ...]}
    Each branch is one stream, so `batch`, `limit`, etc. work across all of its records. Order is
    kept within a branch, but if one drops, splits or groups records, the other may get ahead.
    """
    # build the schema on first use, once every transform is registered
    model_config = ConfigDict(defer_build=True)

    then: Node.section("transform")
    otherwise: Node.section("transform") = Field(default_factory=list, alias="else")

    def stream(self, records):
        def pick(record):
            return 0 if self._matches(content=record.content, meta=record.meta) else 1

        return route(self, records, pick, [self.then, self.otherwise])


class MatchNode(FilterNode):
    """ run the transforms of the case that equals `value`, `else` if none does

    `value` is a jinja expression, as in `filter`. Without `else`, the rest pass unchanged:
        match:
          value: meta.file.suffix
          cases:
            .py: [treesitter: ...]
            .md: [llm: ...]
    Each case is one stream, with the same ordering as the branches of `if`.
    """
    model_config = ConfigDict(defer_build=True)

    condition: str = Field(alias="value")
    cases: dict[Any, Node.section("transform")]
    otherwise: Node.section("transform") = Field(default_factory=list, alias="else")

    def stream(self, records):
        index = {case: i for i, case in enumerate(self.cases)}

        def pick(record):
            return index.get(self._matches(content=record.content, meta=record.meta), len(index))

        return route(self, records, pick, [*self.cases.values(), self.otherwise])
