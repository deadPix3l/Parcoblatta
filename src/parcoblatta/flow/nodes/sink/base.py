from pydantic import BaseModel
from abc import ABC, abstractmethod

class Sink(BaseModel, ABC):

    @abstractmethod
    def write(self, record) -> None:
        raise NotImplementedError(f"{type(self).__name__} can't be written yet")

class StdoutSink(Sink):

    def write(self, record: str) -> None:
        print(record)

