from pathlib import Path
from pydantic import Field

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.validators.list import AutoList
from .base import Sink


class FileSink(ScalarModel, Sink):
    path: AutoList[Path] = Field(default_factory=list)
    def write(self, record) -> None:
        for f in self.path:
            f.write(record)

