import sys
from collections.abc import Iterator

from pydantic import ConfigDict

from parcoblatta.flow.base_models import InferType, Registry
from parcoblatta.flow.record import Record
from abc import ABC, abstractmethod

class Source(InferType, Registry, ABC):
    model_config = ConfigDict(extra="forbid")

    @abstractmethod
    def read(self) -> Iterator:
        """ yield records; not `__iter__`, which BaseModel uses for its fields """
        raise NotImplementedError(f"{type(self).__name__} can't be read yet")

class StdinSource(Source):
    """ yields all of stdin as one `Record`; split it with `lines` """

    def read(self):
        yield Record(sys.stdin.read())

