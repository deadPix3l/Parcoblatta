from contextlib import ExitStack, contextmanager

from pydantic import ConfigDict, PrivateAttr, model_validator

from parcoblatta.flow.failures import attempt

from ..base import Node


class SinkNode(Node):
    """ write each record to one or more sinks, then pass it on unchanged

    Takes the same value as a flow's `sink` section: `sink: {file: out.txt}`
    """
    # build the schema on first use, once every sink is registered
    model_config = ConfigDict(defer_build=True)

    sink: Node.section("sink")
    _is_open: bool = PrivateAttr(default=False)

    @model_validator(mode="before")
    @classmethod
    def unwrap(cls, v):
        # `{sink: ...}` is already this node's own field, not the `{<type>: payload}` shorthand
        return v

    @contextmanager
    def opened(self):
        """ open the sinks, unless they already are: `repeat` holds them open for all of its rounds """
        if self._is_open:
            yield
            return
        with ExitStack() as stack:
            for s in self.sink:
                stack.enter_context(s)
            self._is_open = True
            try:
                yield
            finally:
                self._is_open = False

    def stream(self, records):
        with self.opened():
            for record in records:
                for s in self.sink:
                    with attempt(s, record):
                        s.write_record(record)
                yield record
