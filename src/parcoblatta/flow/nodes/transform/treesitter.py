import importlib
from functools import cache, cached_property
from pathlib import Path

from pydantic import Field, model_validator
from tree_sitter import Language, Parser, Query, QueryCursor, QueryError

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.nodes.source.file import expand
from parcoblatta.flow.validators.list import AutoList
from .base import Transform


@cache
def _language(name: str) -> Language:
    """ `"python"` -> `tree_sitter_python.language()`; the grammar package must be installed """
    try:
        module = importlib.import_module(f"tree_sitter_{name}")
    except ImportError as e:
        raise ValueError(f"no tree-sitter grammar for {name!r}: install `tree-sitter-{name}`") from e
    return Language(module.language())


@cache
def _query(language: str, text: str) -> Query:
    try:
        return Query(_language(language), text)
    except QueryError as e:
        raise ValueError(f"bad tree-sitter query: {e}") from e


class TreeSitterTransform(ScalarModel, Transform):
    """ parse each record's content as `language`; every query match becomes a record

    `query` is inline query text; `file` is `.scm` query files (file, dir, or glob).
    Each output is a dict:
        query:    `inline:<i>` or the query file's stem
        pattern:  index of the pattern that matched
        text:     source text spanning all of the match's captures
        line:     first line of that span (1-based)
        captures: `{name: text}`; a capture that matched several nodes gives a list of texts
    Content that isn't `str` or `bytes` gives no matches.
    """
    query: AutoList[str] = Field(default_factory=list)
    file: AutoList[Path] = Field(default_factory=list)
    language: str = "python"

    @model_validator(mode="after")
    def _compiles(self):
        if not (self.query or self.file):
            raise ValueError("set at least one of: query, file")
        self._queries
        return self

    @cached_property
    def _queries(self) -> list[tuple[str, Query]]:
        sources = [(f"inline:{i}", text) for i, text in enumerate(self.query)]
        try:
            sources += [(path.stem, path.read_text(encoding="utf-8")) for path in expand(self.file)]
        except OSError as e:
            raise ValueError(str(e)) from e
        return [(name, _query(self.language, text)) for name, text in sources]

    def __call__(self, content):
        if isinstance(content, str):
            content = content.encode("utf-8")
        if not isinstance(content, bytes):
            return
        root = Parser(_language(self.language)).parse(content).root_node
        for name, query in self._queries:
            for pattern, captures in QueryCursor(query).matches(root):
                nodes = [node for group in captures.values() for node in group]
                start = min(node.start_byte for node in nodes)
                end = max(node.end_byte for node in nodes)
                yield {
                    "query": name,
                    "pattern": pattern,
                    "text": content[start:end].decode("utf-8", errors="replace"),
                    "line": min(node.start_point.row for node in nodes) + 1,
                    "captures": {
                        capture: texts[0] if len(texts) == 1 else texts
                        for capture, group in captures.items()
                        for texts in [[n.text.decode("utf-8", errors="replace") for n in group]]
                    },
                }
