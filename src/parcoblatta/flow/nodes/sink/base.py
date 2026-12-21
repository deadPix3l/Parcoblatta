import json

from pydantic import ConfigDict

from parcoblatta.flow.base_models import InferType, Registry
from abc import ABC, abstractmethod

class Sink(InferType, Registry, ABC):
    model_config = ConfigDict(extra="forbid")
    """ `with sink: sink.write(record)`; override __enter__/__exit__ to open and close resources """

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return None

    @abstractmethod
    def write(self, record) -> None:
        raise NotImplementedError(f"{type(self).__name__} can't be written yet")

class StdoutSink(Sink):

    def write(self, record) -> None:
        print(record if isinstance(record, str) else json.dumps(record, default=str))

