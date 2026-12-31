import ast
from collections.abc import Callable, Iterator
from dataclasses import replace
from functools import cached_property
from inspect import isgeneratorfunction
from typing import Any

from pydantic import model_validator

from parcoblatta.flow.base_models import ScalarModel

from ..base import Node


class PythonNode(ScalarModel, Node):
    """ run inline python for each record; every value it yields becomes a record

    WARNING:
        this is not sandboxed: only run flows you trust (see `extism` for untrusted code)

    `code` is the body of a generator function that takes `content` and `meta`:
        if content["line"] > 100:
            yield {**content, "file": str(meta["file"])}
    Yield nothing to drop the record; `return` stops early. Outputs keep the record's meta:
    `meta` is a copy, so assigning to it changes nothing.
    """
    code: str

    @model_validator(mode="after")
    def _compiles(self):
        _ = self._func
        return self

    @cached_property
    def _func(self) -> Callable[[Any, dict], Iterator[Any]]:
        scope: dict = {}
        try:
            # insert the parsed code: indenting the text would alter multi-line strings
            module = ast.parse("def transform(content, meta): pass")
            module.body[0].body = ast.parse(self.code).body
            exec(compile(module, "<python transform>", "exec"), scope) # noqa: S102
        except (SyntaxError, ValueError) as e:
            raise ValueError(f"bad python code: {e}") from e
        if not isgeneratorfunction(scope["transform"]):
            raise ValueError("python code must `yield` its output")
        return scope["transform"]

    def transform_record(self, record):
        for content in self._func(record.content, dict(record.meta)):
            yield replace(record, content=content)
