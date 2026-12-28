import sys
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import replace
from typing import Literal, ClassVar, Union

from pydantic import ConfigDict, model_validator

from parcoblatta.flow.base_models import InferType, Registry
from parcoblatta.flow.record import Record
from parcoblatta.utils.decorators import json_or_string

class Node(InferType, Registry):
    """ one step of a flow; the methods a subclass overrides decide where it can be used (see `roles`) """
    model_config = ConfigDict(extra="forbid")
    meta: bool = False

    roles: ClassVar[dict[str, Iterable[str]]] = {
        "source": ("read",),
        "transform": ("__call__", "transform_record", "stream"),
        "sink": ("write",),
    }

    @classmethod
    def node_union(cls, role: str):
        return Union[tuple(node for node in cls.members.values() if node.can_be(role))]

    @classmethod
    def can_be(
        cls,
        type_name: Literal["source", "transform", "sink"],
    ) -> bool:
        return any(
            getattr(cls, f) is not getattr(Node, f)
            for f in Node.roles[type_name]
        )

    # Source functions
    def read(self) -> Iterator[Record]:
        """ yield records; not `__iter__`, which BaseModel uses for its fields """
        raise NotImplementedError(f"{type(self).__name__} can't be read yet")

    # Sink functions
    def __enter__(self):
        """ `with sink: sink.write(record)`; override __enter__/__exit__ to open and close resources """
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

class StdoutNode(Node):
    """ print each record; non-`str` content is written as JSON """

    @json_or_string
    def write(self, record: str) -> None:
        print(record)

class StdinNode(Node):
    """ yields all of stdin as one `Record`; split it with `lines` """

    def read(self):
        yield Record(sys.stdin.read())
