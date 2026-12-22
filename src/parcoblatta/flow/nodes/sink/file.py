import logging
from types import TracebackType
from typing import Self, TextIO
from contextlib import ExitStack
from pathlib import Path
from pydantic import Field, PrivateAttr

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.utils.decorators import json_or_string
from parcoblatta.flow.validators.list import AutoList
from .base import Sink

logger = logging.getLogger(__name__)

class FileSink(ScalarModel, Sink):
    """ write each record to every `path`, followed by `separator`; non-`str` content is written as JSON

    Files are overwritten on each run. Use `separator: ""` to write content exactly as is.
    """
    path: AutoList[Path] = Field(default_factory=list)
    separator: str = "\n"
    _files: list[TextIO] = PrivateAttr(default_factory=list)
    _stack: ExitStack = PrivateAttr(default_factory=ExitStack)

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

