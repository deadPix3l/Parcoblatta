from collections.abc import Iterable, Iterator
from dataclasses import replace

from pydantic import ConfigDict

from parcoblatta.flow.base_models import InferType, Registry
from parcoblatta.flow.record import Record

class Transform(InferType, Registry):
    model_config = ConfigDict(extra="forbid")

    meta: bool = False 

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

