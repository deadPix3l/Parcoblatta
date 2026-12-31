from collections.abc import Callable
from functools import cached_property
from typing import Any

from jinja2 import Environment, StrictUndefined, TemplateError
from pydantic import model_validator

from parcoblatta.flow.base_models import ScalarModel

from ..base import Node


class FilterNode(ScalarModel, Node):
    """ keep records for which `condition` is true; drop the rest

    `condition` is a jinja expression (no `{{ }}`) that sees `content` and `meta`, like `render`:
        `content.line > 100 and "test" not in meta.file | string`
    Undefined variables raise; use `is defined` to test for them.
    """
    condition: str

    @model_validator(mode="after")
    def _compiles(self):
        try:
            _ = self._matches
        except TemplateError as e:
            raise ValueError(f"bad condition {self.condition!r}: {e}") from e
        return self

    @cached_property
    def _matches(self) -> Callable[..., Any]:
        # undefined_to_none=False: otherwise a missing field is None, and silently drops the record
        return Environment(undefined=StrictUndefined).compile_expression(
            self.condition, undefined_to_none=False
        )

    def transform_record(self, record):
        if self._matches(content=record.content, meta=record.meta):
            yield record
