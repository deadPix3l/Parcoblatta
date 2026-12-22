from pydantic import ConfigDict
from parcoblatta.flow.base_models import InferType, Registry
from abc import ABC, abstractmethod

class Sink(InferType, Registry, ABC):
    model_config = ConfigDict(extra="forbid")
    meta: bool = False
    """ write `{**meta, "content": content}` instead of just the content """
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return None

    @abstractmethod
    def write(self, record) -> None:
        raise NotImplementedError(f"{type(self).__name__} can't be written yet")

class StdoutSink(Sink):

    def write(self, record: str) -> None:
        print(record)

