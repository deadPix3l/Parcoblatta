import sys

from pydantic import BaseModel
from parcoblatta.flow.record import Record
from abc import ABC, abstractmethod

class Source(BaseModel, ABC):

    @abstractmethod
    def read(self):
        """ yield records; not `__iter__`, which BaseModel uses for its fields """
        raise NotImplementedError(f"{type(self).__name__} can't be read yet")

class StdinSource(Source):
    """ yields all of stdin as one `Record`; split it with `lines` """

    def read(self):
        yield Record(sys.stdin.read())

