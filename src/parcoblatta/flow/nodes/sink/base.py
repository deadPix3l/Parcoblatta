import json

from pydantic import ConfigDict

from parcoblatta.utils.decorators import json_or_string
from parcoblatta.flow.base_models import InferType, Registry
from abc import ABC, abstractmethod

class Sink(InferType, Registry, ABC):
    model_config = ConfigDict(extra="forbid")
    """ `with sink: sink.write(record)`; override __enter__/__exit__ to open and close resources """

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
    """ print each record; non-`str` content is written as JSON """

    @json_or_string
    def write(self, record: str) -> None:
        print(record)

