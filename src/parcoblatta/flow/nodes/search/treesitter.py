import importlib
from functools import cache, cached_property

from pydantic import model_validator
from tree_sitter import Language, Parser, Query, QueryCursor, QueryError, Node as TreesitterNode

from parcoblatta.flow.base_models import ScalarModel, TextFileScalarModel
from parcoblatta.flow.base_models.textfile import expand_paths

from ..base import Node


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

def collapse_list(l: list):
    if len(l) == 0:
        return None
    if len(l) == 1:
        return l[0]
    return l

def _node_offset(c: TreesitterNode):
    return {
        "start": {
            "row": c.start_point.row + 1,
            "col": c.start_point.column + 1,
            "byte": c.start_byte
            },
        "end": {
            "row": c.end_point.row + 1,
            "col": c.end_point.column + 1,
            "byte": c.end_byte
            },
    }

def _format_capture(c: TreesitterNode):
    return {
        **_node_offset(c),
        "text": c.text.decode("utf-8", errors="replace") if c.text is not None else None,
        "tree": str(c)
    }


class TreeSitterNode(ScalarModel, Node):
    """ parse each record's content as `language`; every query match becomes a record

    `query` is inline query text, or `{file: ...}` for `.scm` query files (file, dir, or glob).
    Each output is a dict:
        query:    `inline:<i>` or the query file's stem
        pattern:  index of the pattern that matched
        text:     source text spanning all of the match's captures
        line:     first line of that span (1-based)
        column:   where the span starts on that line (1-based, in characters)
        captures: `{name: text}`; a capture that matched several nodes gives a list of texts
    Content that isn't `str` or `bytes` gives no matches.
    """
    query: TextFileScalarModel
    language: str = "python"

    @model_validator(mode="after")
    def _compiles(self):
        _ = self._queries
        return self

    @cached_property
    def _queries(self) -> list[tuple[str, Query]]:
        sources = [(f"inline:{i}", text) for i, text in enumerate(self.query.text)]
        try:
            sources += [(path.stem, path.read_text(encoding="utf-8")) for path in expand_paths(self.query.file)]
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
                first_node = min(nodes, key=lambda x: x.start_byte)
                # NOTE: the last node is the one that ends last
                # its possible and even likely the first and last node are the same
                last_node = max(nodes, key=lambda x: x.end_byte)

                yield {
                    "query": name,
                    "pattern": pattern,
                    "text": content[first_node.start_byte:last_node.end_byte].decode("utf-8", errors="replace"),
                    "start": _node_offset(first_node)["start"],
                    "end": _node_offset(last_node)["end"],
                    "captures": {
                        k: collapse_list([_format_capture(i) for i in v])
                        for k,v in captures.items()
                    },
                }
