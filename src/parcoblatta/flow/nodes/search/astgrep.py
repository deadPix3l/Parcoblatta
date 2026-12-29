import json
import re
from dataclasses import replace
from functools import cached_property
from typing import Any

from pydantic import Field, model_validator

from parcoblatta.flow.base_models import ScalarModel

from ..base import Node

_VARIABLE = re.compile(r"(\$+)([A-Z][A-Z0-9_]*)")


def _indent(text: str, index: int) -> str:
    """ leading whitespace of the line that `index` is on """
    return re.match(r"[ \t]*", text[text.rfind("\n", 0, index) + 1:index])[0]


def _reindent(text: str, old: str, new: str) -> str:
    """ change the indentation of every line after the first """
    return re.sub(rf"\n(?:{old})?(?=[^\r\n])", lambda _: "\n" + new, text)


class AstGrepNode(ScalarModel, Node):
    """ find code that looks like `pattern` (https://ast-grep.github.io); every match becomes a record

    Needs the `astgrep` extra: `pip install parcoblatta[astgrep]`.

    `pattern` is code in which `$NAME` matches one node and `$$$NAME` any number of them:
        `def $NAME($$$ARGS): $$$BODY`
    For more control, set `rule` to an ast-grep rule object (`kind`, `has`, `inside`, `any`, ...)
    instead. `constraints` narrow what a `$NAME` can match: `{NAME: {regex: ^test_}}`.
    Each output is a dict:
        text:     source text of the match
        line:     first line of the match (1-based)
        column:   where the match starts on that line (1-based, in characters)
        captures: `{name: text}`; `$$$NAME` gives a list of texts, without punctuation like `,`
    Content that isn't `str` or `bytes` gives no matches.

    `rewrite` is `{key: template}`: each template is filled in with the match's captures and saved
    in the record's meta as `key`, indented to take the place of `text`:
        `{fixed: "logger.info($MSG)"}`
    A capture that isn't in the match is left empty. The source itself is not changed.
    """
    pattern: str | None = None
    rule: dict[str, Any] | None = None
    constraints: dict[str, dict[str, Any]] = Field(default_factory=dict)
    language: str = "python"
    rewrite: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _compiles(self):
        if (self.pattern is None) == (self.rule is None):
            raise ValueError("set exactly one of: pattern, rule")
        try:
            self._find_all("")
        except ImportError as e:
            raise ValueError("ast-grep is not installed: install `parcoblatta[astgrep]`") from e
        except (KeyboardInterrupt, SystemExit):
            raise
        except BaseException as e:  # an unknown language is a rust panic, which isn't an Exception
            raise ValueError(f"bad ast-grep rule or language: {e}") from e
        if "content" in self.rewrite:
            raise ValueError("'content' is reserved, pick another name")
        for template in self.rewrite.values():
            for sigil, name in _VARIABLE.findall(template):
                if self._captures.get(name) != (sigil == "$$$"):
                    raise ValueError(f"rewrite uses {sigil}{name}, which the rule doesn't capture")
        return self

    @cached_property
    def _config(self) -> dict[str, Any]:
        rule = {"pattern": self.pattern} if self.rule is None else self.rule
        return {"rule": rule, "constraints": self.constraints}

    @cached_property
    def _captures(self) -> dict[str, bool]:
        """ `{name: is it a $$$NAME}`; a match can't list its own captures """
        found = _VARIABLE.findall(json.dumps(self._config, default=str))
        return {name: sigil == "$$$" for sigil, name in found}

    def _find_all(self, content: str):
        from ast_grep_py import SgRoot
        return SgRoot(content, self.language).root().find_all(self._config)

    def _rewrite(self, template: str, match, content: str) -> str:
        def fill(variable: re.Match) -> str:
            sigil, name = variable.groups()
            nodes = match.get_multiple_matches(name) if sigil == "$$$" else [match.get_match(name)]
            if not nodes or nodes[0] is None:
                return ""
            start, end = nodes[0].range().start.index, nodes[-1].range().end.index
            return _reindent(content[start:end], _indent(content, start), _indent(template, variable.start()))

        return _reindent(_VARIABLE.sub(fill, template), "", _indent(content, match.range().start.index))

    def _matches(self, content):
        """ `(output, rewrites)` for each match """
        if isinstance(content, bytes):
            content = content.decode("utf-8", errors="replace")
        if not isinstance(content, str):
            return
        for match in self._find_all(content):
            captures = {}
            for name, many in self._captures.items():
                if many:
                    captures[name] = [n.text() for n in match.get_multiple_matches(name) if n.is_named()]
                elif node := match.get_match(name):
                    captures[name] = node.text()
            output = {
                "text": match.text(),
                "line": match.range().start.line + 1,
                "column": match.range().start.column + 1,
                "captures": captures,
            }
            yield output, {key: self._rewrite(t, match, content) for key, t in self.rewrite.items()}

    def __call__(self, content):
        for output, _ in self._matches(content):
            yield output

    def transform_record(self, record):
        for output, rewrites in self._matches(record.content):
            yield replace(record, content=output, meta={**record.meta, **rewrites})
