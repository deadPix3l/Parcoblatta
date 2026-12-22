import logging
from collections.abc import Iterable
from glob import glob
from pathlib import Path

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.record import Record
from parcoblatta.flow.validators.list import AutoList
from .base import Source

logger = logging.getLogger(__name__)


def matches(path: Path) -> list[Path]:
    """ file -> [file]; dir -> `dir/**/*`; glob -> matching files; wildcards skip hidden files and dirs """
    pattern = path / "**" / "*" if path.is_dir() else path
    found = sorted(p for p in map(Path, glob(str(pattern), recursive=True)) if p.is_file())
    if not found:
        raise FileNotFoundError(f"no files found for {str(path)!r}")
    return found


def expand(paths: Iterable[Path]) -> list[Path]:
    """ every file matched by `paths`, in order, without duplicates """
    return list(dict.fromkeys(p for path in paths for p in matches(path)))

class FileSource(ScalarModel, Source):
    """ yields `Record(content, {"file": path})`; `content` is `str`; files that aren't UTF-8 are skipped, or yielded as `bytes` with `binary: true` """
    path: AutoList[Path]
    binary: bool = False

    def read(self):
        for path in expand(self.path):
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
    content: AutoList[str]

    def read(self):
        for text in self.content:
            yield Record(text)
