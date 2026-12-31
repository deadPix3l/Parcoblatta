from pydantic import ConfigDict, Field, model_validator

from ..base import Node
from ..io.sink import SinkNode


def _has_sink(value) -> bool:
    """ is there a `sink` in these transforms, or nested in one of them (e.g. in `if`) """
    if isinstance(value, SinkNode):
        return True
    if isinstance(value, Node):
        value = vars(value)
    if isinstance(value, dict):
        value = list(value.values())
    return isinstance(value, list) and any(map(_has_sink, value))


class RepeatNode(Node):
    """ run the transforms in `do` several times, each round on the output of the one before

        repeat: {times: 3, do: [llm: ...]}
    The same as writing the steps out `times` times: a `batch` without a size waits for the whole
    round, `limit` applies to each round, and a record that fails isn't in later rounds.
    `do` can't contain a `sink`: each round would overwrite the last one's file.
    """
    # build the schema on first use, once every transform is registered
    model_config = ConfigDict(defer_build=True)

    times: int = Field(gt=0)
    do: Node.section("transform")

    @model_validator(mode="after")
    def _no_sinks(self):
        if _has_sink(self.do):
            raise ValueError("`sink` can't be used inside `repeat`; put it after")
        return self

    def stream(self, records):
        for _ in range(self.times):
            for t in self.do:
                records = t.stream(records)
        yield from records
