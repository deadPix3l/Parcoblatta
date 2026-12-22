import logging
from collections.abc import Iterable
from glob import glob
from pathlib import Path

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.record import Record
from parcoblatta.flow.validators.list import AutoList
from .base import Source


class FileSource(ScalarModel, Source):
    """ yields `Record(content, {"file": path})`; `content` is `str`; files that aren't UTF-8 are skipped, or yielded as `bytes` with `binary: true` """
    path: AutoList[Path]

    def read(self):
        for path in self.path: # TODO: globbing
            content = path.read_text()
            yield Record(content, {"file": path})


    content: list[str]
class TextSource(ScalarModel, Source):

    def read(self):
        for text in self.content:
            yield Record(text)
