import logging
from collections.abc import Iterable
from glob import glob
from pathlib import Path

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.record import Record
from parcoblatta.flow.validators.list import AutoList
from parcoblatta.flow.base_models.textfile import expand_paths
from .base import Source

logger = logging.getLogger(__name__)


class FileSource(ScalarModel, Source):
    """ yields `Record(content, {"file": path})`; `content` is `str`; files that aren't UTF-8 are skipped, or yielded as `bytes` with `binary: true` """
    path: AutoList[Path]
    binary: bool = False

    def read(self):
        for path in expand_paths(self.path):
            logger.debug("reading %s", path)
            data = path.read_bytes()
            try:
                content = data.decode("utf-8")
            except UnicodeDecodeError:
                if not self.binary:
                    logger.debug("skipping binary file %s", path)
                    continue
                content = data
            yield Record(content, {"file": path})


class TextSource(ScalarModel, Source):
    """ yields each inline text as a `Record` """
    content: AutoList[str]

    def read(self):
        for text in self.content:
            yield Record(text)
