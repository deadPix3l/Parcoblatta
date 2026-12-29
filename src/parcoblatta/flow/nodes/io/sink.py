from contextlib import ExitStack

from pydantic import ConfigDict, model_validator

from parcoblatta.flow.failures import attempt

from ..base import Node


class SinkNode(Node):
    """ write each record to one or more sinks, then pass it on unchanged

    Takes the same value as a flow's `sink` section: `sink: {file: out.txt}`
    """
    # build the schema on first use, once every sink is registered
    model_config = ConfigDict(defer_build=True)

    sink: Node.section("sink")

    @model_validator(mode="before")
    @classmethod
    def unwrap(cls, v):
        # `{sink: ...}` is already this node's own field, not the `{<type>: payload}` shorthand
        return v

    def stream(self, records):
        with ExitStack() as stack:
            sinks = [stack.enter_context(s) for s in self.sink]
            for record in records:
                for s in sinks:
                    with attempt(s, record):
                        s.write_record(record)
                yield record
