import sys
import json
from dataclasses import replace
from pydantic import ConfigDict
from collections.abc import Iterable, Iterator

from parcoblatta.flow.record import Record
from parcoblatta.flow.base_models import InferType, Registry
from parcoblatta.utils.decorators import json_or_string

class Node(InferType):
    model_config = ConfigDict(extra="forbid")
    meta: bool = False

    # Source functions
    def read(self) -> Iterator:
        """ yield records; not `__iter__`, which BaseModel uses for its fields """
        raise NotImplementedError(f"{type(self).__name__} can't be read yet")

    # Sink functions
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return None

    def write(self, record) -> None:
        raise NotImplementedError(f"{type(self).__name__} can't be written yet")

    # Transform functions
    def __call__(self, content):
        raise NotImplementedError(f"`{self.__class__.__name__}` is not callable!")

    def transform_record(
            self,
            record: Record,
    ) -> Iterator[Record]:
        for content in self(record.content):
            yield replace(record, content=content)

    def stream(self, records: Iterable[Record]) -> Iterator[Record]:
        """ default: `self(record.content)` for each record; each output keeps that record's meta

        Override to keep state across records or to read/write meta.
        """
        for record in records:
            yield from self.transform_record(record)

class Sink(Node, Registry):
    """ `with sink: sink.write(record)`; override __enter__/__exit__ to open and close resources """
    pass

class StdoutSink(Sink):
    """ print each record; non-`str` content is written as JSON """

    @json_or_string
    def write(self, record: str) -> None:
        print(record)

class Source(Node, Registry):
    pass

class StdinSource(Source):
    """ yields all of stdin as one `Record`; split it with `lines` """

    def read(self):
        yield Record(sys.stdin.read())

class Transform(Node, Registry):
    pass

