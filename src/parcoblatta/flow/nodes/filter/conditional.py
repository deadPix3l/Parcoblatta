from collections import deque

from pydantic import ConfigDict, Field

from parcoblatta.flow.failures import attempt

from ..base import Node
from .filter import FilterNode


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
        records = iter(records)
        waiting = {True: deque(), False: deque()}
        branches = {}

        def read() -> bool:
            """ queue the next record for its branch; False at the end """
            for record in records:
                side = None
                with attempt(self, record):
                    side = bool(self._matches(content=record.content, meta=record.meta))
                if side in branches:  # else the condition failed, or it has stopped early, e.g. `limit`
                    waiting[side].append(record)
                return True
            return False

        def feed(side):
            while waiting[side] or read():
                if waiting[side]:
                    yield waiting[side].popleft()

        for side, transforms in ((True, self.then), (False, self.otherwise)):
            branches[side] = feed(side)
            for t in transforms:
                branches[side] = t.stream(branches[side])
        try:
            while branches:
                # read here first, so a branch only looks past its own record if it needs more
                if not any(waiting.values()):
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
