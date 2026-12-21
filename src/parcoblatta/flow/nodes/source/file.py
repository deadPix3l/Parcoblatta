import logging
from collections.abc import Iterable
from glob import glob
from pathlib import Path

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.validators.list import AutoList
from .base import Source

logger = logging.getLogger(__name__)


def matches(path: Path) -> list[Path]:
    """ file -> [file]; dir -> its files, recursively, skipping hidden; glob -> matching files """
    if any(c in str(path) for c in "*?["):
        found = [p for p in map(Path, glob(str(path), recursive=True)) if p.is_file()]
    elif path.is_dir():
        found = [
            p for p in path.rglob("*")
            if p.is_file() and not any(part.startswith(".") for part in p.relative_to(path).parts)
        ]
    else:
        found = [path] if path.is_file() else []
    if not found:
        raise FileNotFoundError(f"no files found for {str(path)!r}")
    return sorted(found)


def expand(paths: Iterable[Path]) -> list[Path]:
    """ every file matched by `paths`, in order, without duplicates """
    return list(dict.fromkeys(p for path in paths for p in matches(path)))

class FileSource(ScalarModel, Source):
    """ `content` is `str`; files that aren't UTF-8 are skipped, or yielded as `bytes` with `binary: true` """
    path: AutoList[Path]
    binary: bool = False

    def read(self):
        for path in expand(self.path):
            data = path.read_bytes()
            try:
                content = data.decode("utf-8")
            except UnicodeDecodeError:
                if not self.binary:
                    logger.debug("skipping binary file %s", path)
                    continue
                content = data
            yield {"file": path, "content": content}


class TextSource(ScalarModel, Source):
    content: AutoList[str]

    def read(self):
        yield from self.content
