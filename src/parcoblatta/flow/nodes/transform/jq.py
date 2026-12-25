import json
from dataclasses import replace
from functools import cached_property
from typing import Annotated

import jq
from pydantic import PlainSerializer, PlainValidator, WithJsonSchema

from parcoblatta.flow.base_models import ScalarModel
from .base import Transform


def _compile(v, info):
    """ ValueError on a bad filter; `$meta` is only defined with `meta: true` """
    if isinstance(v, jq._Program):
        return v
    return jq.compile(v, args={"meta": {}} if info.data.get("meta") else None)


JqProgram = Annotated[
    jq._Program,
    PlainValidator(_compile),
    PlainSerializer(lambda p: p.program_string, return_type=str),
    WithJsonSchema({"type": "string"}),
]


class JqTransform(ScalarModel, Transform):
    """ run `filter` on each record's content; every value it outputs becomes a record

    `str` content is parsed as JSON text: several values in one string (e.g. JSON Lines)
    are each run through the filter. Other content (`dict`, `list`, ...) is passed as is.
    Invalid JSON or a jq runtime error raises `ValueError`.

    With `meta: true` the filter can read the record's meta as `$meta`:
        `{file: $meta.file, name: .captures.name}`
    Meta values that aren't JSON types (e.g. `Path`) are seen as strings.
    """
    filter: JqProgram

    @cached_property
    def _meta_filter(self) -> jq._Program:
        # binds `$meta` from the input, so the filter isn't recompiled for each record
        return jq.compile(f".meta as $meta | .content | (\n{self.filter.program_string}\n)")

    def transform_record(self, record):
        if not self.meta:
            yield from super().transform_record(record)
            return
        content = record.content
        meta = json.loads(json.dumps(record.meta, default=str))
        for value in jq.compile(".").input_text(content) if isinstance(content, str) else [content]:
            for output in self._meta_filter.input_value({"meta": meta, "content": value}):
                yield replace(record, content=output)

    def __call__(self, content):
        yield from (
            self.filter.input_text(content)
            if isinstance(content, str)
            else self.filter.input_value(content)
        )
