import logging
import os
import re
from difflib import unified_diff
from pathlib import Path
from typing import Any, Literal, Self, TextIO

from pydantic import PrivateAttr

from parcoblatta.flow.base_models import ScalarModel

from ..base import Node

logger = logging.getLogger(__name__)


def _patch(old: str, new: str, path: str) -> str:
    """ unified diff that `git apply` accepts """
    # not splitlines(): git only ends lines at \n
    lines = (re.findall(r"[^\n]*\n|[^\n]+", text) for text in (old, new))
    return "".join(
        line if line.endswith("\n") else f"{line}\n\\ No newline at end of file\n"
        for line in unified_diff(*lines, f"a/{path}", f"b/{path}")
    )


def _locate(source: str, match: str | dict[str, Any]) -> tuple[int, int] | None:
    """ span of `match` in `source`; None if it isn't there, or could be in several places """
    if isinstance(match, str):
        match = {"text": match}
    text, line, column = match["text"], match.get("line"), match.get("column")
    first, last = 0, len(source)
    if line is not None:
        starts = [0, *(m.end() for m in re.finditer("\n", source))]
        if not 0 < line <= len(starts):
            return None
        first = starts[line - 1]
        last = starts[line] - 1 if line < len(starts) else len(source)
        if column is not None:
            first = last = first + column - 1
    found = [m.start() for m in re.finditer(f"(?={re.escape(text)})", source) if first <= m.start() <= last]
    return (found[0], found[0] + len(text)) if text and len(found) == 1 else None


class DiffNode(ScalarModel, Node):
    """ write the changes made to each record's file as a patch for `git apply`

    The content is the new text, whatever made it (`llm`, `render`, `subprocess`, `wasm`, ...),
    and `meta.file` is the file it belongs to. `path` is the patch to write, once the flow ends.

    By default the content replaces the whole file. To replace part of it, `keep` the old part
    before changing it, and set `match` to that name:
        transform: [treesitter: (function_definition) @f, keep: old, llm: ...]
        sink: {diff: {path: changes.patch, match: old}}
    The old part is a `treesitter` or `astgrep` match, any `{text, line, column}` (`line` and
    `column` are optional, 1-based), or just its text. It is skipped with a warning if it isn't
    in the file, could be in several places, or overlaps an earlier change.

    The original file is read from disk, or from the meta key named by `source` (`github` files
    aren't on disk: `keep` them first). Paths in the patch are relative to the working directory.
    A final newline that the new text dropped or added is put back as it was.
    """
    path: Path
    match: str | None = None
    source: str | None = None
    # sinks only get the record's meta when this is on
    meta: Literal[True] = True
    _out: TextIO | None = PrivateAttr(default=None)
    _edits: dict[tuple[str, str], list[tuple[int, int, str]]] = PrivateAttr(default_factory=dict)

    def __enter__(self) -> Self:
        self._edits.clear()
        self._out = open(self.path, "w", encoding="utf-8", newline="")
        return self

    def __exit__(self, *exc) -> None:
        with self._out as out:
            for (file, source), edits in self._edits.items():
                parts, end = [], 0
                for start, stop, new in sorted(edits):
                    parts += source[end:start], new
                    end = stop
                out.write(_patch(source, "".join(parts) + source[end:], file))
        logger.info("wrote changes to %d file(s) to %s", len(self._edits), self.path)
        self._edits.clear()

    def write(self, record) -> None:
        new = record["content"]
        if not isinstance(new, str):
            raise TypeError(f"diff needs text content, not {type(new).__name__}")
        for key in ("file", self.match, self.source):
            if key is not None and key not in record:
                raise ValueError(f"diff needs `meta.{key}`")
        file = Path(os.path.relpath(record["file"])).as_posix()
        if file.startswith("../"):
            raise ValueError(f"can't make a patch for {record['file']}: it is outside the working directory")
        source = record[self.source] if self.source else Path(file).read_bytes().decode("utf-8")

        span = (0, len(source)) if self.match is None else _locate(source, record[self.match])
        if span is None:
            logger.warning("skipped a change to %s: can't tell where `%s` is in it", file, self.match)
            return
        start, end = span
        edits = self._edits.setdefault((file, source), [])
        if any(start < b and a < end for a, b, _ in edits):
            logger.warning("skipped a change to %s: it overlaps an earlier one", file)
            return
        old = source[start:end]
        if old.endswith("\n") and new and not new.endswith("\n"):
            new += "\n"
        elif self.match and not old.endswith("\n"):
            new = new.rstrip("\r\n")
        edits.append((start, end, new))
