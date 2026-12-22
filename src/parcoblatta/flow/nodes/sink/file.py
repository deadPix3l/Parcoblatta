from pathlib import Path
from pydantic import Field

from parcoblatta.flow.validators.list import AutoList
from .base import Sink

class FileSink(Sink):

    path: AutoList[Path] = Field(default_factory=list)
    def write(self, record) -> None:
        for f in self.path:
            f.write(record)

