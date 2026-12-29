import logging
from contextlib import ExitStack
from pathlib import Path
from types import TracebackType
from typing import Self, TextIO

from pydantic import PrivateAttr

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.base_models.textfile import expand_paths
from parcoblatta.flow.record import Record
from parcoblatta.flow.validators.list import AutoList
from parcoblatta.utils.decorators import json_or_string

from ..base import Node

logger = logging.getLogger(__name__)


class FileNode(ScalarModel, Node):
    """ read each file matching `path` as a record, or write each record to every `path`

    Source: yields `Record(content, {"file": path})`; `content` is `str`; files that aren't UTF-8
    are skipped, or yielded as `bytes` with `binary: true`.

    Sink: each record is followed by `separator`; non-`str` content is written as JSON.
    Files are overwritten on each run. Use `separator: ""` to write content exactly as is.
    """
    path: AutoList[Path]
    binary: bool = False
    separator: str = "\n"
    _files: list[TextIO] = PrivateAttr(default_factory=list)
    _stack: ExitStack = PrivateAttr(default_factory=ExitStack)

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

    def __enter__(self) -> Self:
        try:
            self._files = [
                self._stack.enter_context(open(f, "w")) for f in self.path
            ]
        except Exception:
            # Close any files already opened if a later file fails to open
            self._stack.close()
            self._files.clear()
            raise
        logger.info("writing to %s", ", ".join(map(str, self.path)))
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        try:
            self._stack.close()
        finally:
            self._files.clear()

    @json_or_string
    def write(self, record) -> None:
        for f in self._files:
            f.write(record + self.separator)


class TextNode(ScalarModel, Node):
    """ yields each inline text as a `Record` """
    content: AutoList[str]

    def read(self):
        for text in self.content:
            yield Record(text)
