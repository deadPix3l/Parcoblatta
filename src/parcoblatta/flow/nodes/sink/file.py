from pathlib import Path
from pydantic import Field

from .base import Sink

class FileSink(Sink):
    path: list[Path] = Field(default_factory=list)

    def write(self, record) -> None:
        for f in self.path:
            f.write(record)

