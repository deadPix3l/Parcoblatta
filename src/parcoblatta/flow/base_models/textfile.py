import logging
from collections.abc import Iterable
from glob import glob
from pathlib import Path

from pydantic import Field, model_validator

from parcoblatta.flow.validators.list import AutoList

from .scalar import ScalarModel

logger = logging.getLogger(__name__)


def matches(path: Path) -> list[Path]:
    """ file -> [file]; dir -> `dir/**/*`; glob -> matching files; wildcards skip hidden files and dirs """
    pattern = path / "**" / "*" if path.is_dir() else path
    found = sorted(p for p in map(Path, glob(str(pattern), recursive=True)) if p.is_file())
    if not found:
        raise FileNotFoundError(f"no files found for {str(path)!r}")
    return found

def expand_paths(paths: Iterable[Path]) -> list[Path]:
    """ every file matched by `paths`, in order, without duplicates """
    return list(dict.fromkeys(p for path in paths for p in matches(path)))

class TextFileScalarModel(ScalarModel):
    text: AutoList[str] = Field(default_factory=list)
    file: AutoList[Path] = Field(default_factory=list)

    @model_validator(mode="after")
    def _at_least_one_text_or_file(self):
        if not (self.text or self.file):
            raise ValueError("set at least one of: text, file")
        return self

    def __iter__(self):
        yield from self.text
        for f in expand_paths(self.file):
            try:
                yield f.read_text()
            except (FileNotFoundError) as e:
                logger.error(f"could not read {f}: {e}")

