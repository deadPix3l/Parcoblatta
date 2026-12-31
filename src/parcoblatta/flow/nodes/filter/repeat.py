from collections.abc import Iterator
from contextlib import ExitStack

from pydantic import ConfigDict, Field

from ..base import Node
from ..io.sink import SinkNode


def _sinks(value) -> Iterator[SinkNode]:
    """ every `sink` in these transforms, or nested in one of them (e.g. in `if`) """
    if isinstance(value, SinkNode):
        yield value
        return
    if isinstance(value, Node):
        value = vars(value)
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        for v in value:
            yield from _sinks(v)


class RepeatNode(Node):
    """ run the transforms in `do` several times, each round on the output of the one before

        repeat: {times: 3, do: [llm: ...]}
    The same as writing the steps out `times` times: a `batch` without a size waits for the whole
    round, `limit` applies to each round, and a record that fails isn't in later rounds.
    A `sink` in `do` is opened once for all rounds, so a file gets the records of every round. It is
    closed after the last one: don't count on reading the file from inside `do`.
    """
    # build the schema on first use, once every transform is registered
    model_config = ConfigDict(defer_build=True)

    times: int = Field(gt=0)
    do: Node.section("transform")

    def stream(self, records):
        with ExitStack() as stack:
            for sink in _sinks(self.do):
                stack.enter_context(sink.opened())
            for _ in range(self.times):
                for t in self.do:
                    records = t.stream(records)
            yield from records
