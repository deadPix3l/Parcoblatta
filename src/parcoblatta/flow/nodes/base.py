from collections.abc import Iterable, Iterator
from dataclasses import dataclass, replace
from typing import Annotated, ClassVar, Literal, Union

from pydantic import BeforeValidator, ConfigDict, Field

from parcoblatta.flow.base_models import InferType, Registry
from parcoblatta.flow.failures import attempt
from parcoblatta.flow.record import Record
from parcoblatta.flow.validators.dict import add_type_to_dict, explode_to_single_key_dicts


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
    def section(cls, role: str):
        """ field type for a list of `role` nodes """
        return Annotated[list, _Section(role), BeforeValidator(explode_to_single_key_dicts)]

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

    def write_record(self, record: Record) -> None:
        """ `write` the content, or a dict of the content and the meta with `meta: true` """
        self.write({**record.meta, "content": record.content} if self.meta else record.content)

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

        A record that fails is reported and skipped (see `Flow.run`).
        Override to keep state across records or to read/write meta.
        """
        for record in records:
            with attempt(self, record):
                yield from self.transform_record(record)


@dataclass(frozen=True)
class _Section:
    """ looks up the node union when pydantic builds the schema, not when the field is declared """
    role: str

    def __get_pydantic_core_schema__(self, source, handler):
        return handler(list[Annotated[
            Node.node_union(self.role),
            Field(discriminator="type"),
            BeforeValidator(add_type_to_dict),
        ]])
